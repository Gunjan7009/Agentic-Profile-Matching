
from projects.recruitment_agent.integrations import filesystem_adapter


def test_list_resumes(monkeypatch):
    monkeypatch.setattr(
        filesystem_adapter,
        "list_files",
        lambda *args, **kwargs: [
            {"name": "candidate.pdf", "extension": ".pdf"}
        ],
    )

    adapter = filesystem_adapter.FileSystemAdapter()
    result = adapter.list_resumes()

    assert result["success"] is True
    assert len(result["data"]) == 1
    assert result["data"][0]["name"] == "candidate.pdf"


def test_read_resume_success(monkeypatch):
    monkeypatch.setattr(
        filesystem_adapter,
        "read_file",
        lambda filepath: {
            "success": True,
            "filename": "candidate.pdf",
            "file_type": "pdf",
            "content": "Python developer with 3 years experience",
            "metadata": {},
            "error": None,
        },
    )

    adapter = filesystem_adapter.FileSystemAdapter()
    result = adapter.read_resume("candidate.pdf")

    assert result["success"] is True
    assert "Python developer" in result["data"]["content"]


def test_read_resume_rejects_invalid_filename():
    adapter = filesystem_adapter.FileSystemAdapter()

    result = adapter.read_resume("../.env")

    assert result["success"] is False
    assert result["error"]["code"] == "INVALID_FILENAME"


def test_search_resume_success(monkeypatch):
    monkeypatch.setattr(
        filesystem_adapter,
        "search_in_file",
        lambda filepath, keyword: {
            "success": True,
            "filename": "candidate.pdf",
            "keyword": keyword,
            "matches": [{"position": 10, "context": "Python developer"}],
            "total_matches": 1,
            "error": None,
        },
    )

    adapter = filesystem_adapter.FileSystemAdapter()
    result = adapter.search_resume("candidate.pdf", "Python")

    assert result["success"] is True
    assert result["data"]["total_matches"] == 1


def test_save_report_success(monkeypatch):
    monkeypatch.setattr(
        filesystem_adapter,
        "write_file",
        lambda filepath, content: {
            "success": True,
            "message": "File created successfully",
            "filepath": filepath,
            "error": None,
        },
    )

    adapter = filesystem_adapter.FileSystemAdapter()
    result = adapter.save_report("test-report", "# Test Report")

    assert result["success"] is True


def test_save_report_rejects_invalid_id():
    adapter = filesystem_adapter.FileSystemAdapter()

    result = adapter.save_report("../test-report", "Report")

    assert result["success"] is False
    assert result["error"]["code"] == "INVALID_REPORT_ID"
