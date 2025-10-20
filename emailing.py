from dotenv import load_dotenv
import os
import smtplib
from email.message import EmailMessage

# ---------------------------------------------------------------------------
# STEP 1: LOAD ENVIRONMENT VARIABLES
# ---------------------------------------------------------------------------
# Using dotenv allows you to store sensitive credentials (email, password)
# in a .env file instead of hardcoding them into the script.
# This is essential for both security and portability.
# ---------------------------------------------------------------------------

load_dotenv()

# Retrieve credentials and addresses from environment variables
PASSWORD = os.getenv("PASSWORD")
EMAIL_SENDER = os.getenv("EMAIL_S")
EMAIL_RECEIVER = os.getenv("EMAIL_R")


# ---------------------------------------------------------------------------
# STEP 2: DEFINE EMAIL-SENDING FUNCTION
# ---------------------------------------------------------------------------
def send_email(image_path: str):
    """
    Sends an email alert containing an image attachment.
    Intended for use by the motion detection system when movement is detected.

    Args:
        image_path (str): Path to the image file to attach to the email.

    Steps:
        1. Compose an email using Python's built-in EmailMessage class.
        2. Attach the image from 'image_path' to the message.
        3. Connect securely to Gmail’s SMTP server.
        4. Authenticate with the sender’s credentials.
        5. Send the message and close the connection.
    """

    # Create a new email message object.
    # EmailMessage simplifies constructing both plain text and multipart emails.
    email_message = EmailMessage()

    # Email metadata (headers)
    email_message["Subject"] = "A New Customer has Shown Up"
    email_message["From"] = EMAIL_SENDER
    email_message["To"] = EMAIL_RECEIVER

    # Plain text body (can be replaced with HTML using .add_alternative())
    email_message.set_content("Hey, we just saw a new customer in the shop!")

    # -----------------------------------------------------------------------
    # ATTACHMENT SECTION
    # -----------------------------------------------------------------------
    # We open the image file in binary mode and read its contents.
    # This binary data will be encoded and attached to the email.
    # -----------------------------------------------------------------------
    with open(image_path, "rb") as file:
        content = file.read()

    # Extract just the filename (e.g. "19.png") for the email attachment label
    filename = os.path.basename(image_path)

    # Attach the image to the message.
    # maintype='image' indicates the main media type.
    # subtype='png' specifies the image format (important for correct decoding).
    email_message.add_attachment(
        content,
        maintype="image",
        subtype="png",
        filename=filename
    )

    # -----------------------------------------------------------------------
    # STEP 3: CONNECT TO GMAIL’S SMTP SERVER
    # -----------------------------------------------------------------------
    # Gmail's SMTP server is at 'smtp.gmail.com' and listens on port 587 for TLS connections.
    #
    # SMTP (Simple Mail Transfer Protocol) is the protocol used to send emails.
    # We use a 'with' statement to ensure the connection is automatically closed.
    # -----------------------------------------------------------------------
    with smtplib.SMTP("smtp.gmail.com", 587) as gmail:
        # Identify ourselves to the mail server
        gmail.ehlo()

        # Secure the connection using TLS encryption.
        # This ensures credentials and message content are transmitted safely.
        gmail.starttls()

        # Log in to the Gmail account using the provided credentials.
        gmail.login(EMAIL_SENDER, PASSWORD)

        # Convert the EmailMessage object to a properly formatted email string
        # and send it to the receiver.
        gmail.sendmail(EMAIL_SENDER, EMAIL_RECEIVER, email_message.as_string())

        # No need to call gmail.quit() because the 'with' block handles cleanup automatically.
        print(f"Email sent successfully to {EMAIL_RECEIVER} with attachment: {filename}")


# ---------------------------------------------------------------------------
# STEP 4: TEST FUNCTION (if run as a standalone script)
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    """
    This section only runs if you execute this file directly:
    python emailing.py

    It serves as a simple test of the email sending feature.
    Make sure the specified image exists in the 'images' folder.
    """
    test_image = "images/19.png"
    if os.path.exists(test_image):
        send_email(image_path=test_image)
    else:
        print(f"Test image not found: {test_image}")
