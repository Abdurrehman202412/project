import base64
from pathlib import Path
from email.message import EmailMessage

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError


# =========================================================
# Gmail API scope
# This scope allows the script to send email only.
# =========================================================

SCOPES = ["https://www.googleapis.com/auth/gmail.send"]


# =========================================================
# Email details
# Change these values according to your requirement.
# =========================================================

TO_EMAIL = "receiver@example.com"

EMAIL_SUBJECT = "Project Submission: Automated Email via Google API"

EMAIL_BODY = """
Dear Sir/Madam,

I hope you are doing well.

This is an automated email sent using Python and the Gmail API.

The purpose of this email is to demonstrate how a Python script can send an email through Google APIs with a clear subject line and a properly formatted message body.

Thank you.

Best regards,
Your Name
"""


# =========================================================
# Authentication function
# =========================================================

def get_gmail_service():
    """
    Authenticates the user with Gmail API.

    First run:
    - Opens browser for Google login
    - Creates token.json automatically

    Next runs:
    - Uses token.json directly
    """

    creds = None
    token_file = Path("token.json")
    credentials_file = Path("credentials.json")

    if token_file.exists():
        creds = Credentials.from_authorized_user_file(str(token_file), SCOPES)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            if not credentials_file.exists():
                raise FileNotFoundError(
                    "credentials.json not found. Please download OAuth credentials "
                    "from Google Cloud Console and place credentials.json in this folder."
                )

            flow = InstalledAppFlow.from_client_secrets_file(
                str(credentials_file),
                SCOPES
            )

            creds = flow.run_local_server(port=0)

        token_file.write_text(creds.to_json(), encoding="utf-8")

    service = build("gmail", "v1", credentials=creds)
    return service


# =========================================================
# Create email message
# =========================================================

def create_email_message(to_email, subject, body):
    """
    Creates a properly formatted email message.
    Gmail API requires the message to be encoded in base64 URL-safe format.
    """

    message = EmailMessage()

    message["To"] = to_email
    message["Subject"] = subject

    message.set_content(body)

    encoded_message = base64.urlsafe_b64encode(
        message.as_bytes()
    ).decode("utf-8")

    return {
        "raw": encoded_message
    }


# =========================================================
# Send email
# =========================================================

def send_email(service, to_email, subject, body):
    """
    Sends email using Gmail API.
    """

    email_message = create_email_message(
        to_email=to_email,
        subject=subject,
        body=body
    )

    sent_message = service.users().messages().send(
        userId="me",
        body=email_message
    ).execute()

    return sent_message


# =========================================================
# Main program
# =========================================================

def main():
    try:
        print("Authenticating with Gmail API...")
        service = get_gmail_service()

        print("Sending email...")
        sent_message = send_email(
            service=service,
            to_email=TO_EMAIL,
            subject=EMAIL_SUBJECT,
            body=EMAIL_BODY
        )

        print("Email sent successfully.")
        print("Message ID:", sent_message.get("id"))

    except HttpError as error:
        print("Gmail API error occurred:")
        print(error)

    except Exception as error:
        print("Error occurred:")
        print(error)


if __name__ == "__main__":
    main()