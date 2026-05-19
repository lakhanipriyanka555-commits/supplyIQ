"""
email_utils.py
--------------
SMTP email alert system.
Credentials are read from st.secrets["email"] — never hardcoded.

Required secrets.toml entries:
    [email]
    smtp_host      = "smtp.gmail.com"
    smtp_port      = 587
    sender_email   = "you@gmail.com"
    sender_password = "your_gmail_app_password"
"""

import smtplib
import ssl
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from datetime import date

import streamlit as st


# ── Config helper ─────────────────────────────────────────────────────────────

def _email_config() -> dict | None:
    """Return email config from secrets, or None if not configured."""
    try:
        cfg = st.secrets["email"]
        return {
            "host": cfg["smtp_host"],
            "port": int(cfg["smtp_port"]),
            "sender": cfg["sender_email"],
            "password": cfg["sender_password"],
        }
    except (KeyError, Exception):
        return None


def email_configured() -> bool:
    return _email_config() is not None


# ── HTML email template ───────────────────────────────────────────────────────

def _build_html(
    product_name: str,
    current_stock: int,
    safety_stock: int,
    reorder_qty: int,
    stockout_date: date | None,
    status: str,
    recipient: str,
) -> str:
    color = "#DC2626" if status == "critical" else "#D97706"
    badge_text = "🚨 CRITICAL" if status == "critical" else "⚠️ WARNING"
    stockout_str = stockout_date.strftime("%B %d, %Y") if stockout_date else "Soon"

    return f"""
<!DOCTYPE html>
<html>
<body style="margin:0;padding:0;background:#F7F9FC;font-family:Inter,Arial,sans-serif;">
  <div style="max-width:560px;margin:32px auto;background:#fff;border-radius:12px;
              border:1px solid #E4E9F0;box-shadow:0 4px 16px rgba(0,0,0,0.06);overflow:hidden;">

    <!-- Header -->
    <div style="background:{color};padding:24px 32px;">
      <div style="color:#fff;font-size:22px;font-weight:700;">📦 SupplyIQ Reorder Alert</div>
      <div style="color:rgba(255,255,255,0.85);font-size:13px;margin-top:4px;">{badge_text}</div>
    </div>

    <!-- Body -->
    <div style="padding:28px 32px;">
      <p style="color:#374151;font-size:15px;margin:0 0 20px;">
        Hi {recipient.split('@')[0].title()},<br><br>
        Your inventory for <strong>{product_name}</strong> requires attention.
      </p>

      <!-- Stats table -->
      <table style="width:100%;border-collapse:collapse;margin-bottom:24px;">
        <tr style="background:#F9FAFB;">
          <td style="padding:12px 16px;border:1px solid #E4E9F0;color:#6B7280;font-size:12px;font-weight:600;text-transform:uppercase;letter-spacing:0.5px;">Metric</td>
          <td style="padding:12px 16px;border:1px solid #E4E9F0;color:#6B7280;font-size:12px;font-weight:600;text-transform:uppercase;letter-spacing:0.5px;">Value</td>
        </tr>
        <tr>
          <td style="padding:12px 16px;border:1px solid #E4E9F0;color:#374151;">Current Stock</td>
          <td style="padding:12px 16px;border:1px solid #E4E9F0;font-weight:600;color:{color};">{current_stock:,} units</td>
        </tr>
        <tr style="background:#F9FAFB;">
          <td style="padding:12px 16px;border:1px solid #E4E9F0;color:#374151;">Safety Stock Level</td>
          <td style="padding:12px 16px;border:1px solid #E4E9F0;font-weight:600;color:#374151;">{safety_stock:,} units</td>
        </tr>
        <tr>
          <td style="padding:12px 16px;border:1px solid #E4E9F0;color:#374151;">Predicted Safety Date</td>
          <td style="padding:12px 16px;border:1px solid #E4E9F0;font-weight:600;color:{color};">{stockout_str}</td>
        </tr>
        <tr style="background:#F9FAFB;">
          <td style="padding:12px 16px;border:1px solid #E4E9F0;color:#374151;">Recommended Reorder</td>
          <td style="padding:12px 16px;border:1px solid #E4E9F0;font-weight:700;color:#16A34A;">{reorder_qty:,} units</td>
        </tr>
      </table>

      <div style="background:{color}1A;border-left:4px solid {color};border-radius:6px;padding:14px 16px;">
        <strong style="color:{color};">Action Required:</strong>
        <span style="color:#374151;"> Place a reorder of {reorder_qty:,} units for {product_name} immediately to prevent a stockout.</span>
      </div>
    </div>

    <!-- Footer -->
    <div style="padding:16px 32px;background:#F9FAFB;border-top:1px solid #E4E9F0;text-align:center;">
      <span style="color:#9CA3AF;font-size:12px;">SupplyIQ · Dynamic Supply Chain Forecaster · Automated Alert</span>
    </div>
  </div>
</body>
</html>
"""


# ── Send function ─────────────────────────────────────────────────────────────

def send_reorder_alert(
    recipient_email: str,
    product_name: str,
    current_stock: int,
    safety_stock: int,
    reorder_qty: int,
    stockout_date: date | None,
    status: str,
) -> tuple[bool, str]:
    """
    Send a reorder alert email.

    Returns
    -------
    (success: bool, message: str)
    """
    cfg = _email_config()
    if not cfg:
        return False, "Email not configured. Add [email] section to secrets.toml."

    try:
        msg = MIMEMultipart("alternative")
        msg["Subject"] = f"⚠️ Reorder Alert — {product_name} Stock {'Critical' if status == 'critical' else 'Warning'}"
        msg["From"] = f"SupplyIQ Alerts <{cfg['sender']}>"
        msg["To"] = recipient_email

        html_body = _build_html(
            product_name, current_stock, safety_stock,
            reorder_qty, stockout_date, status, recipient_email,
        )
        msg.attach(MIMEText(html_body, "html"))

        context = ssl.create_default_context()
        with smtplib.SMTP(cfg["host"], cfg["port"]) as server:
            server.ehlo()
            server.starttls(context=context)
            server.login(cfg["sender"], cfg["password"])
            server.sendmail(cfg["sender"], recipient_email, msg.as_string())

        return True, f"Alert sent to {recipient_email} successfully."
    except smtplib.SMTPAuthenticationError:
        return False, "SMTP authentication failed. Check your email/app-password in secrets.toml."
    except Exception as e:
        return False, f"Failed to send email: {e}"
