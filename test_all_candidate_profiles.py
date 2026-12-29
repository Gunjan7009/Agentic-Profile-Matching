
from projects.recruitment_agent.integrations.filesystem_adapter import (
    FileSystemAdapter
)

from projects.recruitment_agent.services.profile_extractor import (
    extract_basic_profile
)


# ============================================================
# CONFIGURATION
# ============================================================

adapter = FileSystemAdapter()

resume_files = [
    "Aarav_Mehta_Resume.pdf",
    "Aditya_Rao_Resume.docx",
    "Ananya_Kapoor.txt",
    "David_Kowalski_DevOps_Engineer.pdf",
    "Elena_Vance_Marketing_Manager.pdf",
    "Ishita_Verma_Resume.docx",
    "Kavya_Nair_Resume.pdf",
    "Marcus_Chen_Data_Analyst.txt",
    "Meera_Joshi_Resume.docx",
    "Neha_Kapoor_Resume.pdf",
    "Priya_Nair_Product_Manager.docx",
    "Priya_Sharma_Resume.pdf",
    "Rohan_Deshmukh.txt",
    "Rohan_Iyer_Resume.pdf",
    "Sofia_Morales_UX_Designer.txt",
]


# ============================================================
# EXTRACTION COUNTERS
# ============================================================

successful = 0
failed = 0

all_profiles = []


# ============================================================
# PROCESS EACH RESUME
# ============================================================

for filename in resume_files:

    print("\n" + "=" * 80)
    print(f"PROCESSING: {filename}")
    print("=" * 80)

    try:
        # Step 1: Read resume using FileSystemAdapter.
        result = adapter.read_resume(filename)

        if not result.get("success"):
            print(f"FAILED TO READ: {filename}")
            failed += 1
            continue

        resume_text = result["data"]["content"]

        if not resume_text or not resume_text.strip():
            print("FAILED: Resume content is empty")
            failed += 1
            continue

        # Step 2: Extract structured candidate profile.
        candidate = extract_basic_profile(
            filename=filename,
            resume_text=resume_text
        )

        all_profiles.append(candidate)

        # Step 3: Display candidate information.
        print("\nCANDIDATE INFORMATION")
        print("-" * 50)

        print(f"Candidate ID: {candidate.candidate_id}")
        print(f"Name: {candidate.candidate_name}")
        print(f"Email: {candidate.email}")
        print(f"Phone: {candidate.phone}")
        print(f"Location: {candidate.location}")

        # Step 4: Display experience.
        print("\nEXPERIENCE")
        print("-" * 50)

        print(
            f"Total Experience: "
            f"{candidate.total_experience_years}"
        )

        print(
            f"Relevant Experience: "
            f"{candidate.relevant_experience_years}"
        )

        # Step 5: Display skills.
        print("\nSKILLS")
        print("-" * 50)

        if candidate.skills:
            for skill in candidate.skills:
                print(f"- {skill}")
        else:
            print("No skills extracted")

        # Step 6: Display education.
        print("\nEDUCATION")
        print("-" * 50)

        if candidate.education:
            for education in candidate.education:
                print(f"- {education}")
        else:
            print("No education extracted")

        # Step 7: Display certifications.
        print("\nCERTIFICATIONS")
        print("-" * 50)

        if candidate.certifications:
            for certification in candidate.certifications:
                print(f"- {certification}")
        else:
            print("No certifications extracted")

        # Step 8: Display projects.
        print("\nPROJECTS")
        print("-" * 50)

        if candidate.projects:
            for project in candidate.projects:
                print(f"- {project}")
        else:
            print("No projects extracted")

        # Step 9: Display summary.
        print("\nPROFESSIONAL SUMMARY")
        print("-" * 50)

        if candidate.summary:
            print(candidate.summary)
        else:
            print("No summary extracted")

        # Step 10: Display file hash.
        print("\nFILE INFORMATION")
        print("-" * 50)

        print(f"Source File: {candidate.source_file}")
        print(f"File Type: {candidate.file_type}")
        print(f"File Hash: {candidate.file_hash}")
        print(f"Index Version: {candidate.index_version}")

        # Step 11: Validate basic extraction.
        required_fields = [
            candidate.candidate_id,
            candidate.candidate_name,
            candidate.email,
            candidate.phone,
        ]

        if all(required_fields):
            successful += 1
            print("\nSTATUS: SUCCESS")
        else:
            failed += 1
            print("\nSTATUS: INCOMPLETE PROFILE")

            missing = []

            if not candidate.candidate_id:
                missing.append("Candidate ID")

            if not candidate.candidate_name:
                missing.append("Candidate Name")

            if not candidate.email:
                missing.append("Email")

            if not candidate.phone:
                missing.append("Phone")

            print(f"Missing required fields: {', '.join(missing)}")

    except Exception as error:
        failed += 1
        print(f"\nERROR PROCESSING {filename}")
        print(f"Error: {error}")


# ============================================================
# FINAL SUMMARY
# ============================================================

print("\n" + "=" * 80)
print("COMPLETE PROFILE EXTRACTION SUMMARY")
print("=" * 80)

print(f"Total resumes: {len(resume_files)}")
print(f"Successful: {successful}")
print(f"Failed or incomplete: {failed}")

print("\nFIELD EXTRACTION SUMMARY")
print("-" * 50)

print(
    f"Names extracted: "
    f"{sum(1 for p in all_profiles if p.candidate_name)}"
)

print(
    f"Emails extracted: "
    f"{sum(1 for p in all_profiles if p.email)}"
)

print(
    f"Phone numbers extracted: "
    f"{sum(1 for p in all_profiles if p.phone)}"
)

print(
    f"Locations extracted: "
    f"{sum(1 for p in all_profiles if p.location)}"
)

print(
    f"Skills extracted: "
    f"{sum(1 for p in all_profiles if p.skills)}"
)

print(
    f"Experience extracted: "
    f"{sum(1 for p in all_profiles if p.total_experience_years is not None)}"
)

print(
    f"Education extracted: "
    f"{sum(1 for p in all_profiles if p.education)}"
)

print(
    f"Certifications extracted: "
    f"{sum(1 for p in all_profiles if p.certifications)}"
)

print(
    f"Projects extracted: "
    f"{sum(1 for p in all_profiles if p.projects)}"
)

print(
    f"Summaries extracted: "
    f"{sum(1 for p in all_profiles if p.summary)}"
)

print("\n" + "=" * 80)
