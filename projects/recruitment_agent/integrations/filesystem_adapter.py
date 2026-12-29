
"""Adapter connecting Recruitment Agent to File System Assistant."""

from pathlib import Path

from projects.file_system_assistant.fs_tools import (
    list_files,
    read_file,
    search_in_file,
    write_file,
)


class FileSystemAdapter:
    """Provides recruitment-friendly access to existing file tools."""

    def __init__(self):
        self.resume_directory = "resumes"
        self.report_directory = "summaries/recruitment_reports"

    def list_resumes(self, extension=None):
        """List available resume files."""
        files = list_files(
            self.resume_directory,
            extension=extension
        )

        return {
            "success": True,
            "data": files,
            "error": None,
        }

    def read_resume(self, filename):
        """Read a resume using its filename."""
        if not filename or Path(filename).name != filename:
            return {
                "success": False,
                "data": None,
                "error": {
                    "code": "INVALID_FILENAME",
                    "message": "Please provide a valid resume filename.",
                    "retryable": False,
                },
            }

        result = read_file(
            f"{self.resume_directory}/{filename}"
        )

        if not result["success"]:
            return {
                "success": False,
                "data": None,
                "error": {
                    "code": "RESUME_READ_FAILED",
                    "message": result["error"],
                    "retryable": False,
                },
            }

        return {
            "success": True,
            "data": result,
            "error": None,
        }

    def search_resume(self, filename, keyword):
        """Search for a keyword inside a resume."""
        if not filename or Path(filename).name != filename:
            return {
                "success": False,
                "data": None,
                "error": {
                    "code": "INVALID_FILENAME",
                    "message": "Please provide a valid resume filename.",
                    "retryable": False,
                },
            }

        result = search_in_file(
            f"{self.resume_directory}/{filename}",
            keyword,
        )

        if not result["success"]:
            return {
                "success": False,
                "data": None,
                "error": {
                    "code": "RESUME_SEARCH_FAILED",
                    "message": result["error"],
                    "retryable": False,
                },
            }

        return {
            "success": True,
            "data": result,
            "error": None,
        }

    def save_report(self, report_id, content):
        """Save a recruitment report."""
        if not report_id or Path(report_id).name != report_id:
            return {
                "success": False,
                "data": None,
                "error": {
                    "code": "INVALID_REPORT_ID",
                    "message": "Please provide a valid report ID.",
                    "retryable": False,
                },
            }

        result = write_file(
            f"{self.report_directory}/{report_id}.md",
            content,
        )

        if not result["success"]:
            return {
                "success": False,
                "data": None,
                "error": {
                    "code": "REPORT_SAVE_FAILED",
                    "message": result["error"],
                    "retryable": False,
                },
            }

        return {
            "success": True,
            "data": result,
            "error": None,
        }
