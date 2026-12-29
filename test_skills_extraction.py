
from projects.recruitment_agent.integrations.filesystem_adapter import (
    FileSystemAdapter
)
from projects.recruitment_agent.services.profile_extractor import (
    extract_resume_sections,
    extract_skills
)

adapter = FileSystemAdapter()

filename = "Aarav_Mehta_Resume.pdf"

result = adapter.read_resume(filename)

if not result.get("success"):
    print("Resume reading failed:", result.get("error"))
else:
    resume_text = result["data"]["content"]

    sections = extract_resume_sections(resume_text)
    skills = extract_skills(sections)

    print("\nEXTRACTED SKILLS")
    print("=" * 50)

    for skill in skills:
        print("-", skill)

    print("\nTotal skills:", len(skills))
