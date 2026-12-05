import ipaddress
import re
import socket
import unicodedata
from contextlib import closing
from urllib.parse import urljoin, urlparse, urlunsplit

import certifi
import pymupdf
import urllib3
from bs4 import BeautifulSoup

from modules.report_tables import compare_rows
from modules.schemas import IngestionResult

# Configuration

MAX_PDF_SIZE = 50 * 1024 * 1024
MAX_WEB_SIZE = 5 * 1024 * 1024

MAX_PDF_PAGES = 300
MAX_TEXT_CHARS = 1_000_000

MIN_TEXT_CHARS = 20

REQUEST_TIMEOUT = (5, 15)
MAX_REDIRECTS = 3

# Custom exception


class IngestionError(Exception):
    """Raised when input cannot be processed."""


# Text cleaning


def clean_text(text: str) -> str:

    if not isinstance(text, str):
        raise IngestionError("Input must contain text.")

    # Normalize Unicode characters.
    text = unicodedata.normalize("NFC", text)

    # Normalize line endings.
    text = text.replace("\r\n", "\n")
    text = text.replace("\r", "\n")

    # Normalize whitespace characters.
    text = text.replace("\u00a0", " ")
    text = text.replace("\u202f", " ")

    # Remove invisible characters.
    text = re.sub(r"[\u200b-\u200d\ufeff\u00ad]", "", text)

    # Remove unwanted control characters.
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", text)

    # Collapse repeated spaces and tabs.
    text = re.sub(r"[ \t]+", " ", text)

    # Clean whitespace around line breaks.
    text = re.sub(r" *\n *", "\n", text)

    # Preserve paragraph boundaries.
    text = re.sub(r"\n{3,}", "\n\n", text)

    return text.strip()


# Validation


def validate_text(text: str):
    if len(text.strip()) < MIN_TEXT_CHARS:
        raise IngestionError(
            "Not enough readable text was found. Provide a longer sustainability claim."
        )

    if len(text) > MAX_TEXT_CHARS:
        raise IngestionError(
            "The extracted text is too large. "
            "Please provide a smaller document "
            "or a relevant sustainability section."
        )

    if not any(char.isalpha() for char in text):
        raise IngestionError("No readable language was detected.")


# Standardized result


def build_result(
    company: str,
    source_type: str,
    source_name: str,
    raw_text: str,
    source_url: str | None = None,
    page_count: int | None = None,
    warnings: list[str] | None = None,
) -> IngestionResult:

    if not isinstance(company, str) or not company.strip():
        raise IngestionError("Please provide a company name.")

    cleaned = clean_text(raw_text)

    validate_text(cleaned)

    return IngestionResult(
        company=company.strip(),
        source_type=source_type,
        source_name=source_name,
        source_url=source_url,
        raw_text=raw_text,
        clean_text=cleaned,
        word_count=len(cleaned.split()),
        character_count=len(cleaned),
        page_count=page_count,
        warnings=warnings or [],
    )


# Raw text ingestion


def ingest_text(company: str, text: str) -> IngestionResult:

    return build_result(
        company=company, source_type="text", source_name="User-provided text", raw_text=text
    )


# Pdf ingestion


def ingest_pdf(
    company: str, pdf_bytes: bytes, filename: str = "document.pdf", page_range=None
) -> IngestionResult:

    if not pdf_bytes:
        raise IngestionError("The uploaded PDF is empty.")

    if len(pdf_bytes) > MAX_PDF_SIZE:
        raise IngestionError("PDF exceeds the 50 MB size limit.")

    if b"%PDF-" not in pdf_bytes[:1024]:
        raise IngestionError("The uploaded file is not a valid PDF.")

    pages = []
    warnings = []
    unreadable_pages = []
    table_checks = []
    total_chars = 0

    try:
        with pymupdf.open(stream=pdf_bytes, filetype="pdf") as document:
            if document.needs_pass:
                raise IngestionError("Password-protected PDFs are not supported.")

            page_count = len(document)

            if page_count == 0:
                raise IngestionError("The PDF contains no pages.")

            if page_count > MAX_PDF_PAGES:
                raise IngestionError(
                    f"PDF contains {page_count} pages. "
                    f"Maximum supported: {MAX_PDF_PAGES}. "
                    "Upload a smaller section."
                )

            first, last = page_range or (1, page_count)
            if not 1 <= first <= last <= page_count:
                raise IngestionError(f"Choose PDF pages between 1 and {page_count}, in order.")
            if page_range:
                warnings.append(
                    f"Review limited to PDF pages {first} through {last} of {page_count}."
                )
            for page_number in range(first, last + 1):
                page = document[page_number - 1]
                blocks = page.get_text("blocks")
                page_text = "\n".join(" ".join(b[4].split()) for b in blocks if b[6] == 0)
                if "Status" in page_text and re.search(r"by [0-9.]+%", page_text):
                    try:
                        for table in page.find_tables().tables:
                            table_checks.extend(compare_rows(table.extract(), page_number))
                    except (ValueError, RuntimeError):
                        warnings.append(f"Table layout could not be read on page {page_number}.")

                if len(page_text) < MIN_TEXT_CHARS:
                    unreadable_pages.append(page_number)
                    continue

                formatted = f"[Page {page_number}]\n{page_text}"

                total_chars += len(formatted)

                if total_chars > MAX_TEXT_CHARS:
                    raise IngestionError(
                        "PDF text exceeds the analysis limit. Upload only relevant report sections."
                    )

                pages.append(formatted)

    except IngestionError:
        raise

    except Exception as error:
        raise IngestionError("Unable to read the PDF. The document may be corrupted.") from error

    if not pages:
        raise IngestionError(
            "No extractable text was found. "
            "This may be a scanned or image-only PDF. "
            "Use a searchable PDF or paste its text."
        )

    if unreadable_pages:
        warnings.append(
            "Pages with insufficient extractable text: " + ", ".join(map(str, unreadable_pages))
        )

    result = build_result(
        company=company,
        source_type="pdf",
        source_name=filename,
        raw_text="\n\n".join(pages),
        page_count=page_count,
        warnings=warnings,
    )
    result.table_checks = table_checks
    return result


# Website url validation


def validate_url(url: str):
    try:
        parsed = urlparse(url)

        if parsed.scheme not in ("http", "https"):
            raise IngestionError("Only HTTP and HTTPS URLs are supported.")

        hostname = parsed.hostname

        if not hostname:
            raise IngestionError("Please provide a valid website URL.")

        if parsed.username or parsed.password:
            raise IngestionError("URLs containing credentials are not supported.")

        port = parsed.port

        if port is not None and port not in (80, 443):
            raise IngestionError("Only standard web ports are supported.")

        addresses = socket.getaddrinfo(
            hostname, port or (443 if parsed.scheme == "https" else 80), type=socket.SOCK_STREAM
        )

        # Reject local and non-public network addresses.
        for address in addresses:
            ip = ipaddress.ip_address(address[4][0])

            if not ip.is_global or ip.is_multicast:
                raise IngestionError("Private and local network URLs are not allowed.")

        return parsed, addresses[0][4][0]

    except IngestionError:
        raise

    except (ValueError, OSError) as error:
        raise IngestionError("Invalid or unreachable website address.") from error


# Website download


def download_website(url: str, *, research=False):
    limit = 20 * 1024 * 1024 if research else MAX_WEB_SIZE
    for _ in range(MAX_REDIRECTS + 1):
        parsed, address = validate_url(url)
        host = parsed.hostname.encode("idna").decode("ascii")
        if parsed.scheme == "https":
            pool = urllib3.HTTPSConnectionPool(
                address,
                parsed.port or 443,
                server_hostname=host,
                assert_hostname=host,
                cert_reqs="CERT_REQUIRED",
                ca_certs=certifi.where(),
            )
        else:
            pool = urllib3.HTTPConnectionPool(address, parsed.port or 80)
        path = urlunsplit(("", "", parsed.path or "/", parsed.query, ""))
        try:
            with (
                pool,
                closing(
                    pool.urlopen(
                        "GET",
                        path,
                        headers={
                            "Host": parsed.netloc,
                            "Accept-Encoding": "identity",
                            "User-Agent": "GreenCheckAI/1.0",
                        },
                        timeout=urllib3.Timeout(connect=5, read=10),
                        retries=False,
                        redirect=False,
                        preload_content=False,
                    )
                ) as response,
            ):
                if response.status in (301, 302, 303, 307, 308):
                    location = response.headers.get("Location")
                    if not location:
                        raise IngestionError("Website redirect has no destination.")
                    url = urljoin(url, location)
                    continue
                if response.status != 200:
                    raise IngestionError(f"Website returned HTTP {response.status}.")
                mime = response.headers.get("Content-Type", "").lower().split(";")[0].strip()
                allowed = {"text/html", "application/xhtml+xml", "text/plain"}
                if research:
                    allowed.update({"application/pdf", "text/csv", "application/json"})
                if mime not in allowed:
                    raise IngestionError("Provide a text or HTML page, or upload the PDF directly.")
                if response.headers.get("Content-Encoding", "identity").lower() != "identity":
                    raise IngestionError("This page requires compression. Paste its visible text.")
                body = response.read(limit + 1, decode_content=False)
                if len(body) > limit:
                    raise IngestionError(
                        f"Website exceeds the {limit // (1024 * 1024)} MB download limit."
                    )
                return body, url
        except (urllib3.exceptions.HTTPError, OSError, ValueError) as error:
            raise IngestionError("Could not retrieve the website. Try pasting its text.") from error
    raise IngestionError("Website redirected too many times.")


# Html text extraction


def extract_html_text(html: bytes):
    soup = BeautifulSoup(html, "html.parser")

    title = soup.title.get_text(" ", strip=True) if soup.title else "Website"

    # Remove irrelevant website elements.
    for tag in soup(
        [
            "script",
            "style",
            "noscript",
            "nav",
            "footer",
            "header",
            "aside",
            "form",
            "button",
            "iframe",
            "svg",
        ]
    ):
        tag.decompose()

    # Prefer the primary article or main content.
    main = soup.find("main")

    if main is None:
        main = soup.find(attrs={"role": "main"})

    if main is None:
        main = soup.find("article")

    if main is None:
        main = soup.body

    if main is None:
        main = soup

    text = main.get_text(separator="\n", strip=True)

    return title, text


# Website ingestion


def ingest_url(company: str, url: str) -> IngestionResult:

    if not isinstance(url, str) or not url.strip():
        raise IngestionError("Please enter a website URL.")

    url = url.strip()

    if "://" not in url:
        url = "https://" + url

    html, final_url = download_website(url)

    title, raw_text = extract_html_text(html)

    if len(raw_text.strip()) < MIN_TEXT_CHARS:
        raise IngestionError(
            "Not enough website text was found. "
            "The page may require JavaScript. "
            "Paste its visible text manually."
        )

    warnings = [
        (
            "Website extraction may omit JavaScript-rendered "
            "content, charts, images and interactive tables."
        )
    ]

    return build_result(
        company=company,
        source_type="url",
        source_name=title,
        source_url=final_url,
        raw_text=raw_text,
        warnings=warnings,
    )


# Unified entry point


def ingest(
    company: str, source_type: str, content, filename: str = "document.pdf", page_range=None
) -> IngestionResult:

    source_type = source_type.strip().lower()

    if source_type == "text":
        return ingest_text(company, content)

    if source_type == "pdf":
        return ingest_pdf(company, content, filename, page_range)

    if source_type == "url":
        return ingest_url(company, content)

    raise IngestionError(f"Unsupported input type: {source_type}")
