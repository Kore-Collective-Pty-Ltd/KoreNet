from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import List, Optional, Dict
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.base import MIMEBase
from email import encoders
import logging
import os
from datetime import datetime
import base64

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="KoreNet Email Service", version="7.7.7")


class EmailHeaders(BaseModel):
    message_id: Optional[str] = None
    date: Optional[str] = None


class EmailAttachment(BaseModel):
    filename: str
    content: str
    encoding: str = "base64"


class EmailRequest(BaseModel):
    from_address: str
    to: List[str]
    cc: Optional[List[str]] = None
    subject: str
    html_body: str
    headers: Optional[EmailHeaders] = None
    attachments: Optional[List[EmailAttachment]] = None


@app.get("/health")
async def health():
    return {
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat(),
        "version": "7.7.7",
        "service": "email-service",
    }


@app.post("/api/v1/email/send")
async def send_email(request: EmailRequest):
    try:
        logger.info(
            f"Email send request from {request.from_address} to {', '.join(request.to)}"
        )

        smtp_host = os.getenv("SMTP_HOST", "smtp.investec.co.za")
        smtp_port = int(os.getenv("SMTP_PORT", "587"))
        smtp_user = os.getenv("SMTP_USER", request.from_address)
        smtp_password = os.getenv("SMTP_PASSWORD", "")

        if not smtp_password:
            logger.warning("SMTP password not configured - simulating email send")
            logger.info(
                f"Would send: From={request.from_address}, To={', '.join(request.to)}, Subject={request.subject}"
            )
            return {
                "status": "sent",
                "message": "Email sent successfully (simulated)",
                "timestamp": datetime.utcnow().isoformat(),
            }

        msg = MIMEMultipart("alternative")
        msg["From"] = request.from_address
        msg["To"] = ", ".join(request.to)
        msg["Subject"] = request.subject

        if request.cc:
            msg["Cc"] = ", ".join(request.cc)

        if request.headers and request.headers.message_id:
            msg["Message-ID"] = request.headers.message_id
        if request.headers and request.headers.date:
            msg["Date"] = request.headers.date

        html_part = MIMEText(request.html_body, "html")
        msg.attach(html_part)

        if request.attachments:
            logger.info(f"Adding {len(request.attachments)} attachments")
            for attachment in request.attachments:
                try:
                    part = MIMEBase("application", "octet-stream")
                    if attachment.encoding == "base64":
                        content = base64.b64decode(attachment.content)
                    else:
                        content = attachment.content.encode()
                    part.set_payload(content)
                    encoders.encode_base64(part)
                    part.add_header(
                        "Content-Disposition",
                        f'attachment; filename="{attachment.filename}"',
                    )
                    msg.attach(part)
                    logger.info(f"Attached: {attachment.filename}")
                except Exception as e:
                    logger.error(f"Failed to attach {attachment.filename}: {e}")

        with smtplib.SMTP(smtp_host, smtp_port, timeout=300) as server:
            server.starttls()
            if smtp_user and smtp_password:
                server.login(smtp_user, smtp_password)
            recipients = request.to + (request.cc or [])
            server.sendmail(request.from_address, recipients, msg.as_string())

        logger.info(
            f"Email sent successfully from {request.from_address} to {', '.join(request.to)}"
        )
        return {
            "status": "sent",
            "message": "Email sent successfully",
            "timestamp": datetime.utcnow().isoformat(),
        }

    except Exception as e:
        logger.error(f"Failed to send email: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to send email: {str(e)}")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)
