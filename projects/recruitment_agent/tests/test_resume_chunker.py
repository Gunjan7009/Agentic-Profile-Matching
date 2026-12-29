
from projects.recruitment_agent.services.resume_chunker import ResumeChunker


def test_identifies_resume_sections():

    text = """
    Aarav Mehta

    PROFESSIONAL SUMMARY
    Backend developer with 3 years of experience.

    TECHNICAL SKILLS
    Python, FastAPI, SQL, Docker.

    WORK EXPERIENCE
    Developed backend APIs using Python.

    EDUCATION
    B.Tech Computer Science.
    """

    chunker = ResumeChunker()
    chunks = chunker.chunk_resume(text)

    sections = [chunk["section"] for chunk in chunks]

    assert "summary" in sections
    assert "skills" in sections
    assert "experience" in sections
    assert "education" in sections


def test_empty_resume_returns_empty_list():

    chunker = ResumeChunker()

    assert chunker.chunk_resume("") == []
    assert chunker.chunk_resume("   ") == []


def test_long_text_is_split_into_multiple_chunks():

    chunker = ResumeChunker(
        max_chunk_size=100,
        overlap=20
    )

    text = "Python developer " * 100

    chunks = chunker.chunk_resume(text)

    assert len(chunks) > 1
    assert all(
        len(chunk["content"]) <= 100
        for chunk in chunks
    )


def test_unknown_section_is_preserved_as_general():

    text = """
    Aarav Mehta

    SOME CUSTOM SECTION
    Worked on backend applications.
    """

    chunker = ResumeChunker()
    chunks = chunker.chunk_resume(text)

    assert chunks[0]["section"] == "general"


def test_certifications_section():

    text = """
    Aarav Mehta

    CERTIFICATIONS
    AWS Certified Developer.
    """

    chunker = ResumeChunker()
    chunks = chunker.chunk_resume(text)

    assert any(
        chunk["section"] == "certifications"
        for chunk in chunks
    )
