# Tested runtime dependency inventory

Snapshot measured by Quality audit run 47661155027 for the v0.3 source. The release asset runtime-licenses.json records the exact publication environment. Optional model/browser/QA and Debian system dependencies retain their own licenses and are outside this core table. No third-party source is vendored into the Python wheel.

| Distribution | Tested version | License metadata |
| --- | --- | --- |
| annotated-doc | 0.0.7 | MIT |
| annotated-types | 0.8.0 | MIT |
| anyio | 4.16.0 | MIT |
| click | 8.5.1 | BSD-3-Clause |
| fastapi | 0.165.2 | MIT |
| h11 | 0.16.0 | MIT |
| idna | 3.21 | BSD-3-Clause |
| lxml | 6.2.1 | BSD-3-Clause |
| opentelemetry-api | 1.46.1 | Apache-2.0 |
| pillow | 13.0.0 | MIT-CMU |
| pydantic | 2.14.4 | MIT |
| pydantic_core | 2.50.5 | MIT |
| pypdf | 6.21.4 | BSD-3-Clause |
| python-docx | 1.2.0 | MIT |
| resumeforge-ats | 0.3.0 | MIT |
| starlette | 1.10.0 | BSD-3-Clause |
| typing-inspection | 0.4.5 | MIT |
| typing_extensions | 4.16.0 | PSF-2.0 |
| uvicorn | 0.55.0 | BSD-3-Clause |

These core metadata expressions are permissive and compatible with distributing ResumeForge's own source under MIT, while retaining each dependency's terms. Metadata review does not replace notices supplied by dependency distributions. See docs/runtime-licenses.json for upstream project links and THIRD_PARTY_NOTICES.md for separate executables and opt-in models.
