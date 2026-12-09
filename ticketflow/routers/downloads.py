"""HTTP response for a generated file, used by the API and the web panel."""

from urllib.parse import quote

from fastapi.responses import Response

from ticketflow.services.exports import ExportFile


def download(file: ExportFile) -> Response:
    # filename* carries the real name; filename is an ASCII fallback for old clients.
    fallback = file.name.encode("ascii", errors="replace").decode().replace("?", "_")
    return Response(
        file.content,
        media_type=file.media_type,
        headers={
            "Content-Disposition": f"attachment; filename=\"{fallback}\"; filename*=UTF-8''{quote(file.name)}",
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )
