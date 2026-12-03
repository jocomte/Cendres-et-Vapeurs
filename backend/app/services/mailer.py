"""Envoi du code 2FA par SMTP (Gmail, Mailtrap, ou tout autre serveur SMTP).
Repris du serveur de mamad (server/mailer.py), configuré via app.core.config."""
import smtplib
import ssl
from email.message import EmailMessage
from email.utils import formataddr

from app.core.config import get_settings


class MailError(Exception):
    """Levée quand le serveur SMTP refuse ou ne répond pas."""


def _html(code: str, minutes: int) -> str:
    # E-mail aux couleurs du site. Styles en ligne : la plupart des clients mail ignorent <style>.
    digits = "".join(
        f'<span style="display:inline-block;width:38px;margin:0 3px;padding:10px 0;background:#0E0B09;'
        f'border:2px solid #B87333;border-radius:4px;color:#F0C987;font-size:26px;font-weight:bold;">{d}</span>'
        for d in code
    )
    return f"""\
<!doctype html>
<html lang="fr"><body style="margin:0;padding:0;background:#120F0C;">
  <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:#120F0C;padding:32px 12px;">
    <tr><td align="center">
      <table role="presentation" width="100%" cellpadding="0" cellspacing="0"
             style="max-width:520px;background:#1C1713;border:3px solid #B87333;border-radius:6px;font-family:'Courier New',monospace;color:#EFE6D2;">
        <tr><td style="padding:22px 28px;border-bottom:4px solid #B87333;background:#0E0B09;">
          <div style="font-size:22px;letter-spacing:3px;color:#F0C987;">CENDRES &amp; VAPEUR</div>
          <div style="font-size:11px;letter-spacing:3px;color:#C9B89A;">COMPTOIR DE LA ZONE FRANCHE · AN 12</div>
        </td></tr>
        <tr><td style="padding:28px;">
          <p style="margin:0 0 6px;font-size:11px;letter-spacing:3px;color:#B87333;">TÉLÉGRAMME · PREUVE DE CITOYENNETÉ</p>
          <p style="margin:0 0 18px;font-size:15px;line-height:1.5;">Voici votre code d'accès au Comptoir :</p>
          <div style="text-align:center;margin:0 0 18px;">{digits}</div>
          <p style="margin:0 0 8px;font-size:13px;color:#C9B89A;">Il expire dans <strong style="color:#F0C987;">{minutes} minutes</strong>.</p>
          <p style="margin:0;font-size:13px;color:#C9B89A;">Vous n'êtes pas à l'origine de cette demande ? Ignorez ce télégramme : sans le code, personne n'entre.</p>
        </td></tr>
        <tr><td style="padding:14px 28px;border-top:1px dashed #5a4632;font-size:11px;color:#8a7a62;">
          La Guilde ne vous demandera jamais ce code. Ne le transmettez à personne.
        </td></tr>
      </table>
    </td></tr>
  </table>
</body></html>"""


def send_otp(to: str, code: str) -> None:
    s = get_settings()
    minutes = max(1, s.otp_ttl_seconds // 60)

    if s.mail_mode == "console":
        # Mode test : aucun e-mail, le code s'affiche dans le terminal (texte ASCII pour la console Windows)
        print("\n" + "=" * 52, flush=True)
        print("  MODE TEST (SMTP non configure dans backend/.env)", flush=True)
        print(f"  Code 2FA pour {to} :  {code}", flush=True)
        print("=" * 52 + "\n", flush=True)
        return

    msg = EmailMessage()
    msg["Subject"] = f"Votre code d'accès au Comptoir — {code}"
    msg["From"] = formataddr(("Cendres & Vapeur", s.smtp_sender))
    msg["To"] = to
    msg.set_content(
        f"Cendres & Vapeur — Preuve de citoyenneté\n\n"
        f"Votre code d'accès : {code}\nIl expire dans {minutes} minutes.\n\n"
        f"Si vous n'êtes pas à l'origine de cette demande, ignorez ce message."
    )
    msg.add_alternative(_html(code, minutes), subtype="html")

    security = s.smtp_security.lower()
    try:
        context = ssl.create_default_context()
        if security == "ssl":
            server = smtplib.SMTP_SSL(s.smtp_host, s.smtp_port, context=context, timeout=15)
        else:
            server = smtplib.SMTP(s.smtp_host, s.smtp_port, timeout=15)
        with server:
            if security == "starttls":
                server.starttls(context=context)
            if s.smtp_user:
                server.login(s.smtp_user, s.smtp_password_clean)
            server.send_message(msg)
    except smtplib.SMTPAuthenticationError as exc:
        raise MailError("identifiants SMTP refusés (pour Gmail : mot de passe d'application requis).") from exc
    except smtplib.SMTPSenderRefused as exc:
        raise MailError("expéditeur refusé : vérifiez SMTP_USER et SMTP_FROM dans backend/.env.") from exc
    except (smtplib.SMTPException, OSError) as exc:
        raise MailError(f"serveur SMTP injoignable ou refus d'envoi ({exc.__class__.__name__}).") from exc
