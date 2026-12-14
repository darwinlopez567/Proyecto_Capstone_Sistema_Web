# Envío de correos por SMTP con la configuración del .env.

from django.conf import settings
from django.core.mail import EmailMultiAlternatives

from core.interfaces import EmailMessage, EmailSender


class SmtpEmailSender(EmailSender):
    def send(self, message: EmailMessage) -> None:
        email = EmailMultiAlternatives(
            subject=message.subject,
            body=message.body,
            from_email=settings.DEFAULT_FROM_EMAIL,
            to=message.to,
        )
        if message.html_body:
            email.attach_alternative(message.html_body, "text/html")
        for name, content in message.attachments:
            email.attach(name, content)
        email.send(fail_silently=False)
