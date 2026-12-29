
from projects.recruitment_agent.integrations.filesystem_adapter import (
    FileSystemAdapter
)
from projects.recruitment_agent.services.profile_extractor import (
    extract_basic_profile
)

adapter = FileSystemAdapter()

filename = "Aarav_Mehta_Resume.pdf"

result = adapter.read_resume(filename)

if not result.get("success"):
    print("Resume reading failed:", result.get("error"))
else:
    resume_text = result["data"]["content"]

    print("\nRESUME HEADER:")
    print("-" * 50)
    print("\n".join(resume_text.splitlines()[:15]))

    candidate = extract_basic_profile(
        filename=filename,
        resume_text=resume_text
    )

    print("\nCANDIDATE PROFILE")
    print("=" * 50)

    for field, value in candidate.model_dump().items():
        print(f"{field}: {value}")
