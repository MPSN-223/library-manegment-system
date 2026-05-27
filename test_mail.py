import smtplib
from email.message import EmailMessage

EMAIL_ADDRESS = "nubiyafathima0@gmail.com"
EMAIL_PASSWORD = "ihnp joti bttl myyj"   # app password

msg = EmailMessage()
msg["From"] = EMAIL_ADDRESS
msg["To"] = "nubiyafathima0@gmail.com"
msg["Subject"] = "Test Mail"
msg.set_content("This is a test email")

with smtplib.SMTP("smtp.gmail.com", 587) as server:
    server.starttls()
    server.login(EMAIL_ADDRESS, EMAIL_PASSWORD)
    server.send_message(msg)

print("MAIL SENT")
