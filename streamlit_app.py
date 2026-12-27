"""Session-only Streamlit interface for Python and browser-based deployments."""

import sys
from pathlib import Path

import streamlit as st

from resumeforge.ingestion import extract_bytes, parse
from resumeforge.optimizer import Config, metrics, optimize, requirements, verify

IN_BROWSER = sys.platform == "emscripten"
RESUME_LIMIT = 16_000
JOB_LIMIT = 6_000
MAX_REQUIREMENTS = 32
EXAMPLES = Path(__file__).parent / "examples"
state = st.session_state

st.set_page_config(page_title="ResumeForge ATS", page_icon=":material/description:",
                   layout="centered")

# Keep private bytes out of Streamlit's shared media URLs. Only static source
# goes into the component. The visitor's text is data, never HTML or JS.
download = st.components.v2.component(
    "resume_download",
    html="<button type='button'>Download resume (.txt)</button>",
    css="""
    button { background: #087664; color: white; padding: .7rem 1.2rem; border: 0;
             border-radius: .8rem; font: inherit; font-weight: 600; cursor: pointer }
    button:hover { background: #045646 }
    """,
    js="""
    export default function({parentElement, data}) {
        const button = parentElement.querySelector("button");
        button.onclick = () => {
            const file = new Blob([data], {type: "text/plain;charset=utf-8"});
            const link = document.createElement("a");
            link.href = URL.createObjectURL(file);
            link.download = "resumeforge.txt";
            link.click();
            setTimeout(() => URL.revokeObjectURL(link.href), 1000);
        };
        return () => { button.onclick = null; };
    }
    """,
)


def clear():
    revision = state.get("revision", 0) + 1
    state.clear()
    state.revision = revision


def load_example():
    clear()
    state.resume = (EXAMPLES / "resume.txt").read_text(encoding="utf-8")
    state.job = (EXAMPLES / "optimization-jd.txt").read_text(encoding="utf-8")
    state.sample = (state.resume, state.job)
    state.project = "Synthetic beam project"
    state.claims = "Performed finite element analysis of a demonstration beam."


def extract_upload(data, suffix):
    if not IN_BROWSER:
        return extract_bytes(data, "resume" + suffix)
    # The page uses a dedicated, non-shared WebAssembly worker. It has no
    # subprocesses or access to the server file system. Keep parse()'s limits.
    try:
        return parse(data, suffix)
    except Exception:  # noqa: BLE001 - avoid exposing private parser diagnostics.
        raise ValueError("The document could not be read in this browser") from None


def read_upload(key):
    state.pop("notice", None)
    file = state[key]
    if file is None:
        return
    state.resume = ""
    try:
        report = extract_upload(file.getvalue(), Path(file.name).suffix.lower())
    except (OSError, ValueError):
        state.notice = "Couldn’t extract this file. Try a text-based file or paste the text."
        return
    if len(report["text"]) > RESUME_LIMIT:
        state.notice = "This file is too long. Paste up to 16,000 characters instead."
        return
    state.resume = report["text"]
    state.notice = " ".join(report["warnings"]) or "File loaded. Review the text before comparing."


def compare(resume, job):
    if not resume.strip() or not job.strip():
        raise ValueError("Add both a resume and a job description.")
    if (len(resume) > RESUME_LIMIT or len(job) > JOB_LIMIT
            or len(resume.splitlines()) > 400 or job.count(";") + job.count("\n") > 120):
        raise ValueError("Shorten the documents or remove extra line breaks and try again.")
    if any(ord(c) < 32 and c not in "\r\n\t" for c in resume + job):
        raise ValueError("Remove nonprinting control characters before comparing.")
    if len(requirements(job)) > MAX_REQUIREMENTS:
        raise ValueError("Focus the description on up to 32 recognized requirements.")
    return metrics(resume, job)


def build_facts(project, claims):
    lines = [line.strip() for line in claims.splitlines() if line.strip()]
    if not project.strip() or not 1 <= len(lines) <= 5:
        raise ValueError("Give the project a name and enter one to five full statements.")
    if len(project) > 100 or " — " in project or any(len(line) > 400 for line in lines):
        raise ValueError("Use a simple project name and at most 400 characters per statement.")
    if len(set(lines)) != len(lines):
        raise ValueError("Remove duplicate statements before continuing.")
    # IDs, sources and statuses are fixed here. No registry references or
    # uploaded ledgers can enter the local source resolution path.
    return [{"id": f"claim-{i}", "scope": project.strip(), "claim": line,
             "status": "USER_CONFIRMED", "source": "Visitor confirmation"}
            for i, line in enumerate(lines, start=1)]


def draft(facts):
    config = Config(policy="multiobjective", rounds=5, max_evaluations=16, seconds=8)
    result = optimize(state.original, state.description, facts, config, ":memory:")
    if not verify(result["text"], state.original, result["ids"], facts):
        raise ValueError("The draft failed reconstruction. Please check the evidence.")
    state.result = {key: result[key] for key in ("text", "ids", "best")}


def documents():
    st.subheader("Compare your resume")
    st.write("Find the skills you already cover and see what evidence could close a gap.")
    if IN_BROWSER:
        st.caption("Your documents stay in this tab. Clear the session when you finish. "
                   "Refreshing the page starts a new comparison.")
    else:
        st.caption("This server processes your text and files. Remove personal details or run locally. "
                   "No external scoring or AI services are called.")
    st.button("Try the example", icon=":material/science:", on_click=load_example)
    file_key = f"file-{state.get('revision', 0)}"
    st.file_uploader("Import a resume or paste below", type=["txt", "pdf", "docx"],
                     key=file_key, on_change=read_upload, args=(file_key,), max_upload_size=5,
                     help="Up to 5 MB. Review extracted text carefully. Layout is not retained.")
    if state.get("notice"):
        st.info(state.notice)
    with st.form(f"documents-{state.get('revision', 0)}"):
        left, right = st.columns(2)
        left.text_area("Resume", key="resume", height=205, max_chars=RESUME_LIMIT,
                       placeholder="Paste your experience, projects and skills…")
        right.text_area("Job description", key="job", height=205, max_chars=JOB_LIMIT,
                        placeholder="Paste the role’s requirements and preferred skills…")
        if st.form_submit_button("Compare requirements", type="primary", width="stretch"):
            try:
                state.baseline = compare(state.resume, state.job)
            except ValueError as exc:
                st.error(str(exc))
                return
            pair = (state.resume, state.job)
            if (("sample" in state and pair != state.sample)
                    or ("original" in state and state.original != state.resume)):
                # Never carry a different candidate's claims into a new resume.
                state.pop("project", None)
                state.pop("claims", None)
                state.pop("sample", None)
            state.original, state.description = pair
            st.rerun()


def edit_documents():
    state.resume, state.job = state.original, state.description
    for key in ("baseline", "result", "notice"):
        state.pop(key, None)


def coverage(report):
    rows = report["requirements"]
    count = sum(row["match"] for row in rows)
    return f"{count} of {len(rows)}" if rows else "Unscored"


def breakdown(report):
    if not report["requirements"]:
        st.warning("No recognized skills found. Review the wording manually or edit the description.")
    else:
        st.caption("Coverage counts recognized requirements. It cannot predict an employer’s score.")
        with st.container(border=True):
            for row in report["requirements"]:
                flag, skill = st.columns([1, 3])
                if row["match"]:
                    flag.badge("Matched", color="green")
                else:
                    flag.badge("Gap", color="orange")
                skill.text(" / ".join(dict.fromkeys(row["alternatives"])))
                skill.text("Job · " + row["quote"])
                hits = [hit for group in row["context"].values() for hit in group["occurrences"]]
                supported = next((hit for hit in hits if hit["classification"] == "affirmative"), None)
                if supported:
                    skill.text("Resume · " + supported["text"])
                elif hits:
                    skill.caption("Excluded mention · check for limited or negated experience.")
                    skill.text(hits[0]["text"])
    if report["eligibility_review"] or report["unclassified_lines"]:
        with st.expander("Review eligibility and unscored lines", expanded=True):
            st.caption("Confirm qualifications and other conditions separately.")
            for item in report["eligibility_review"]:
                st.text(f"{item['category'].title()} · {item['quote']}")
            conditions = {item["quote"] for item in report["eligibility_review"]}
            for line in report["unclassified_lines"]:
                if line.strip() not in conditions:
                    st.text(line)


def evidence():
    st.subheader("Review the match")
    st.metric("Requirements covered", coverage(state.baseline))
    breakdown(state.baseline)
    st.button("Edit documents", on_click=edit_documents)
    st.subheader("Add supporting evidence")
    st.write("Use one project or role. Keep each statement complete, including any limits "
             "on your experience. Only selected statements will be added.")
    with st.form("evidence"):
        project = st.text_input("Project or role", value=state.get("project", ""), max_chars=100)
        claims = st.text_area("Statements · one per line", value=state.get("claims", ""),
                              max_chars=2004, placeholder="Built a SQL report for daily orders.")
        confirmed = st.checkbox("I confirm these statements for this project or the synthetic example.")
        if st.form_submit_button("Optimize resume", type="primary"):
            if not confirmed:
                st.warning("Confirm the statements to include them in the search.")
                return
            try:
                facts = build_facts(project, claims)
                draft(facts)
            except ValueError as exc:
                st.error(str(exc))
                return
            state.project, state.claims = project, claims
            st.rerun()
    if st.button("Keep original and review"):
        draft([])
        st.rerun()


def review():
    result = state.result
    st.subheader("Review your draft")
    before, after = st.columns(2)
    before.metric("Original coverage", coverage(state.baseline))
    after.metric("Draft coverage", coverage(result["best"]))
    if result["ids"]:
        st.success("Original text preserved. The draft adds the following evidence.")
        st.code(result["text"][len(state.original):].strip(), language=None, wrap_lines=True)
        st.caption("You confirmed the statements. ResumeForge cannot authenticate them.")
    else:
        st.info("No evidence added. Your original text is unchanged.")
    with st.expander("See remaining gaps and matches"):
        breakdown(result["best"])
    st.button("Edit evidence", on_click=state.pop, args=("result",))
    st.subheader("Download")
    selected = result["text"]
    if result["ids"]:
        version = st.radio("Choose a version", ["Draft", "Original"], horizontal=True)
        if version == "Original":
            selected = state.original
    st.code(selected, language=None, wrap_lines=True)
    st.caption("Plain text · UTF-8 · Check every line before applying. File layout is not preserved.")
    download(data=selected, key="download-original" if selected == state.original else "download-draft")


def main():
    logo, action = st.columns([3, 1])
    logo.markdown("### :green[:material/description:] ResumeForge ATS")
    action.button("Clear session", on_click=clear)
    stage = 3 if "result" in state else 2 if "baseline" in state else 1
    st.progress(stage / 3, text=f"Step {stage} of 3  ·  Compare → Optimize → Review")
    (documents, evidence, review)[stage - 1]()


main()
