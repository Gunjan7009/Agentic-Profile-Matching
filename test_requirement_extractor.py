
import json

from projects.recruitment_agent.services.requirement_extractor import (
    RequirementExtractor,
)


job_description = """
Job Title: Python Backend Developer

Experience: 2–4 years

Job Description:

We are looking for a skilled Python Backend Developer to join our
engineering team. The ideal candidate should have experience designing,
developing, testing, and maintaining scalable backend applications
and REST APIs.

Required Skills and Qualifications:

- Strong programming knowledge and hands-on experience with Python.
- Experience developing backend applications using FastAPI or Django.
- Good understanding of REST API development and API design principles.
- Experience working with relational databases such as PostgreSQL or MySQL.
- Understanding of database design, queries, and optimization.
- Knowledge of authentication and authorization mechanisms.
- Experience integrating third-party APIs and external services.
- Strong debugging and problem-solving skills.
- Experience writing unit tests and integration tests.
- Understanding of Git and version control.

Good-to-Have Skills:

- Basic experience with AWS services such as EC2 and S3.
- Familiarity with Docker and containerization.
- Knowledge of CI/CD pipelines.
- Experience with pytest.
- Familiarity with Redis and caching mechanisms.
- Experience deploying and monitoring backend applications in cloud environments.

Responsibilities:

- Design, develop, and maintain backend services using Python.
- Build scalable and secure REST APIs.
- Work with frontend developers to integrate backend services.
- Design and optimize database queries.
- Implement authentication and authorization.
- Write unit and integration tests.
- Debug application issues and improve performance.
- Participate in code reviews and technical discussions.
- Collaborate with the team to deliver reliable software solutions.

Education:

Bachelor's degree in Computer Science, Information Technology,
Engineering, or a related field.

Experience Requirement:

Candidates should have at least 2 years of professional experience
in Python backend development.
"""


def main():
    print("=" * 60)
    print("RECRUITMENT REQUIREMENT EXTRACTION TEST")
    print("=" * 60)

    print("\nJD length:", len(job_description.strip()), "characters")

    if not job_description.strip():
        raise ValueError("Job description is empty.")

    print("\nInitializing Requirement Extractor...")

    extractor = RequirementExtractor()

    print("Extractor initialized successfully.")

    print("\nExtracting requirements from JD...")

    result = extractor.extract_requirements(job_description)

    print("\n" + "=" * 60)
    print("EXTRACTION RESULT")
    print("=" * 60)

    print(json.dumps(result, indent=2, ensure_ascii=False))

    if result["success"]:
        data = result["data"]

        print("\n" + "=" * 60)
        print("EXTRACTED REQUIREMENTS SUMMARY")
        print("=" * 60)

        print("\nJob Title:", data["job_title"])

        print(
            "\nMinimum Experience:",
            data["minimum_experience_years"],
            "years",
        )

        print("\nRequired Skills:")
        for skill in data["required_skills"]:
            print("-", skill)

        print("\nPreferred Skills:")
        for skill in data["preferred_skills"]:
            print("-", skill)

        print("\nRole Keywords:")
        for keyword in data["role_keywords"]:
            print("-", keyword)

        print("\nProject Keywords:")
        for keyword in data["project_keywords"]:
            print("-", keyword)

        print("\nRequired Education:")
        for education in data["required_education"]:
            print("-", education)

        print("\nPreferred Certifications:")
        for certification in data["preferred_certifications"]:
            print("-", certification)

    else:
        print("\nExtraction failed!")
        print("Error:", result["error"])


if __name__ == "__main__":
    main()
