from projects.recruitment_agent.integrations.filesystem_adapter import (
    FileSystemAdapter
)
from projects.recruitment_agent.services.profile_extractor import (
    extract_resume_sections
)

adapter = FileSystemAdapter()

filename = "Aarav_Mehta_Resume.pdf"

result = adapter.read_resume(filename)

if not result.get("success"):
    print("Failed:", result.get("error"))
else:
    resume_text = result["data"]["content"]

    sections = extract_resume_sections(resume_text)

    print("\nEXTRACTED RESUME SECTIONS")
    print("=" * 60)

    for section, content in sections.items():
        print(f"\nSECTION: {section}")
        print("-" * 60)
        print(content[:500])