# digest_template.py
# Email-safe (table-based, inline-styled) HTML template with dark-mode + mobile support.
import html
from datetime import datetime
from email.utils import parseaddr
from zoneinfo import ZoneInfo

INBOX_URL = "https://mail.google.com/mail/u/0/#inbox"
FONT = "-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,'Helvetica Neue',Arial,sans-serif"
AVATAR_COLORS = ["#6366F1", "#EC4899", "#14B8A6", "#F59E0B", "#8B5CF6", "#0EA5E9", "#10B981", "#F43F5E"]

CSS = """
  body,table,td,a{-webkit-text-size-adjust:100%;-ms-text-size-adjust:100%}
  table,td{mso-table-lspace:0pt;mso-table-rspace:0pt}
  img{border:0;outline:none;text-decoration:none}
  a{text-decoration:none}
  @media (max-width:620px){
    .container{width:100% !important}
    .px{padding-left:20px !important;padding-right:20px !important}
    .stat{display:block !important;width:100% !important;padding:0 0 10px 0 !important}
    .h1{font-size:28px !important;line-height:34px !important}
    .hide-m{display:none !important}
  }
  @media (prefers-color-scheme:dark){
    .bg-body{background-color:#0B0F19 !important}
    .bg-card{background-color:#151B2B !important}
    .bg-soft{background-color:#1B2236 !important}
    .t-main{color:#F3F4F6 !important}
    .t-sub{color:#9CA3AF !important}
    .bd{border-color:#273049 !important}
    .card-imp{background-color:#2A1518 !important}
    .card-fu{background-color:#2A2210 !important}
    .pill-imp{background-color:#4A1D22 !important;color:#FCA5A5 !important}
    .pill-fu{background-color:#4A3A12 !important;color:#FCD34D !important}
  }
"""


def e(s):
    return html.escape(str(s or ""), quote=True)


def _greeting(now):
    h = now.hour
    return "Good morning" if h < 12 else ("Good afternoon" if h < 17 else "Good evening")


def _avatar(sender):
    name, addr = parseaddr(sender)
    display = name or addr or "?"
    initial = next((c for c in display if c.isalnum()), "?").upper()
    color = AVATAR_COLORS[sum(map(ord, addr or display)) % len(AVATAR_COLORS)]
    return display, initial, color


def _stat(count, label, color):
    return (
        f"<td class='stat' width='33.33%' style='padding:0 6px'>"
        f"<table role='presentation' width='100%' cellpadding='0' cellspacing='0'>"
        f"<tr><td class='bg-card bd' align='center' style='background:#FFFFFF;border:1px solid #E5E7EB;"
        f"border-top:4px solid {color};border-radius:12px;padding:16px 8px'>"
        f"<div class='t-main' style=\"font:800 32px/36px {FONT};color:#111827\">{count}</div>"
        f"<div class='t-sub' style=\"font:600 11px/16px {FONT};color:#6B7280;letter-spacing:1px;"
        f"text-transform:uppercase;padding-top:2px\">{label}</div>"
        f"</td></tr></table></td>"
    )


def _card(item, important):
    em, r = item
    accent = "#EF4444" if important else "#F59E0B"
    bg = "#FEF2F2" if important else "#FFFBEB"
    card_cls = "card-imp" if important else "card-fu"
    pill_cls = "pill-imp" if important else "pill-fu"
    pill_bg, pill_fg = ("#FEE2E2", "#B91C1C") if important else ("#FEF3C7", "#B45309")
    display, initial, color = _avatar(em["from"])

    action = ""
    if r.get("action"):
        action = (
            f"<div style='padding-top:10px'><span class='{pill_cls}' style=\"display:inline-block;"
            f"background:{pill_bg};color:{pill_fg};font:700 12px/16px {FONT};padding:5px 10px;"
            f"border-radius:999px\">&#10140;&nbsp; {e(r['action'])}</span></div>"
        )
    link = ""
    if em.get("link"):
        link = (
            f"<div style='padding-top:12px'><a href='{e(em['link'])}' style=\"font:700 13px/18px {FONT};"
            f"color:{accent}\">Open in Gmail &rarr;</a></div>"
        )

    return (
        f"<table role='presentation' width='100%' cellpadding='0' cellspacing='0' style='margin-bottom:12px'>"
        f"<tr><td class='{card_cls}' style='background:{bg};border-left:4px solid {accent};"
        f"border-radius:12px;padding:16px 18px'>"
        f"<table role='presentation' width='100%' cellpadding='0' cellspacing='0'><tr>"
        f"<td width='52' valign='top'><table role='presentation' cellpadding='0' cellspacing='0'><tr>"
        f"<td align='center' valign='middle' width='40' height='40' style=\"background:{color};"
        f"border-radius:20px;color:#FFFFFF;font:700 16px/40px {FONT}\">{e(initial)}</td></tr></table></td>"
        f"<td valign='top'>"
        f"<div class='t-main' style=\"font:700 16px/22px {FONT};color:#111827\">{e(em['subject'])}</div>"
        f"<div class='t-sub' style=\"font:500 12px/18px {FONT};color:#6B7280;padding-top:2px\">"
        f"{e(display)} &middot; {e(em['date'])}</div>"
        f"<div class='t-main' style=\"font:400 14px/21px {FONT};color:#374151;padding-top:8px\">"
        f"{e(r.get('reason', ''))}</div>"
        f"{action}{link}"
        f"</td></tr></table></td></tr></table>"
    )


def _section_header(emoji, title, subtitle, count):
    return (
        f"<table role='presentation' width='100%' cellpadding='0' cellspacing='0' style='margin:28px 0 14px'>"
        f"<tr><td><div class='t-main' style=\"font:800 20px/26px {FONT};color:#111827\">"
        f"{emoji}&nbsp; {title} <span class='t-sub' style='color:#9CA3AF;font-weight:600'>({count})</span></div>"
        f"<div class='t-sub' style=\"font:400 13px/18px {FONT};color:#6B7280;padding-top:2px\">{subtitle}</div>"
        f"</td></tr></table>"
    )


def _button(url, label):
    return (
        f"<table role='presentation' cellpadding='0' cellspacing='0' style='margin-top:22px'><tr>"
        f"<td align='center' bgcolor='#FFFFFF' style='border-radius:10px'>"
        f"<a href='{e(url)}' style=\"display:inline-block;padding:14px 28px;font:700 15px/20px {FONT};"
        f"color:#312E81;background:#FFFFFF;border-radius:10px\">{label} &rarr;</a></td></tr></table>"
    )


def build_html(emails, results, lookback_hours=13):
    now = datetime.now(ZoneInfo("Asia/Kolkata"))
    groups = {"important": [], "follow_up": [], "not_required": []}
    for em in emails:
        r = results.get(em["id"], {"category": "follow_up", "reason": "Could not be classified — please review.", "action": ""})
        cat = r.get("category") if r.get("category") in groups else "follow_up"
        groups[cat].append((em, r))

    n_imp, n_fu, n_ns = (len(groups[k]) for k in ("important", "follow_up", "not_required"))
    minutes = max(1, round(n_imp * 2 + n_fu * 1))
    next_brief = "7:00 PM IST" if now.hour < 12 else "7:00 AM IST"

    if not emails:
        headline, sub = "Inbox zero energy &#10024;", "No new emails since the last briefing. Enjoy the quiet."
    elif n_imp == 0:
        headline, sub = "Nothing urgent right now &#10024;", f"{n_fu} to follow up when you have a moment &middot; {n_ns} safely ignorable."
    else:
        word = "email needs" if n_imp == 1 else "emails need"
        headline = f"{n_imp} {word} your attention"
        sub = f"Plus {n_fu} to follow up &middot; {n_ns} safely ignorable &middot; about {minutes} min to clear."

    preheader = f"{n_imp} important, {n_fu} follow-up, {n_ns} skippable — your {now.strftime('%I:%M %p').lstrip('0')} briefing."

    # ── Sections ──
    body = []
    if n_imp:
        body.append(_section_header("&#128308;", "Important", "Needs your attention soon", n_imp))
        body += [_card(i, True) for i in groups["important"]]
    if n_fu:
        body.append(_section_header("&#128993;", "Follow up", "Not urgent, but don&rsquo;t let these slip", n_fu))
        body += [_card(i, False) for i in groups["follow_up"]]
    if n_ns:
        rows = []
        for idx, (em, r) in enumerate(groups["not_required"]):
            display, _, _ = _avatar(em["from"])
            border = "border-top:1px solid #E5E7EB;" if idx else ""
            rows.append(
                f"<tr><td class='bd' style='{border}padding:10px 0'>"
                f"<div class='t-main' style=\"font:600 13px/18px {FONT};color:#374151\">{e(em['subject'][:90])}</div>"
                f"<div class='t-sub' style=\"font:400 12px/16px {FONT};color:#9CA3AF\">{e(display)}</div></td></tr>"
            )
        body.append(_section_header("&#9898;", "Safe to ignore", "Newsletters, alerts &amp; FYIs &mdash; no action needed", n_ns))
        body.append(
            f"<table role='presentation' width='100%' cellpadding='0' cellspacing='0'><tr>"
            f"<td class='bg-soft' style='background:#F9FAFB;border-radius:12px;padding:6px 18px'>"
            f"<table role='presentation' width='100%' cellpadding='0' cellspacing='0'>{''.join(rows)}</table>"
            f"</td></tr></table>"
        )
    if not emails:
        body.append(
            f"<div class='t-sub' style=\"text-align:center;padding:40px 0;font:400 15px/22px {FONT};color:#6B7280\">"
            f"&#127881; Nothing new in the last {lookback_hours} hours.</div>"
        )

    return f"""<!DOCTYPE html>
<html lang="en" xmlns="http://www.w3.org/1999/xhtml">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="light dark">
<meta name="supported-color-schemes" content="light dark">
<title>Inbox Briefing</title>
<style>{CSS}</style>
</head>
<body class="bg-body" style="margin:0;padding:0;background:#F3F4F6">
<div style="display:none;max-height:0;overflow:hidden;opacity:0;color:transparent">{e(preheader)}&#8199;&zwnj;&#8199;&zwnj;&#8199;&zwnj;&#8199;&zwnj;</div>
<table role="presentation" class="bg-body" width="100%" cellpadding="0" cellspacing="0" style="background:#F3F4F6">
<tr><td align="center" style="padding:24px 12px">

  <table role="presentation" class="container" width="640" cellpadding="0" cellspacing="0" style="width:640px;max-width:640px">

    <!-- HERO -->
    <tr><td class="px" bgcolor="#312E81" style="background-color:#312E81;background-image:linear-gradient(135deg,#1E1B4B 0%,#4F46E5 60%,#7C3AED 100%);border-radius:20px 20px 0 0;padding:36px 36px 40px">
      <table role="presentation" width="100%" cellpadding="0" cellspacing="0"><tr>
        <td style="font:800 12px/16px {FONT};letter-spacing:2.5px;color:#C7D2FE">&#9993;&nbsp; INBOX BRIEFING</td>
        <td align="right" class="hide-m" style="font:600 12px/16px {FONT};color:#C7D2FE">{now.strftime('%a, %d %b %Y')}</td>
      </tr></table>
      <div style="font:600 16px/22px {FONT};color:#A5B4FC;padding-top:26px">{_greeting(now)} &#128075;</div>
      <div class="h1" style="font:800 36px/42px {FONT};color:#FFFFFF;padding-top:6px;letter-spacing:-0.5px">{headline}</div>
      <div style="font:400 15px/23px {FONT};color:#E0E7FF;padding-top:10px">{sub}</div>
      {_button(INBOX_URL, "Open Gmail")}
    </td></tr>

    <!-- STATS -->
    <tr><td class="px bg-card" style="background:#FFFFFF;padding:0 30px">
      <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="margin-top:-22px"><tr>
        {_stat(n_imp, "Important", "#EF4444")}
        {_stat(n_fu, "Follow-up", "#F59E0B")}
        {_stat(n_ns, "Skippable", "#9CA3AF")}
      </tr></table>
    </td></tr>

    <!-- BODY -->
    <tr><td class="px bg-card" style="background:#FFFFFF;padding:8px 36px 36px">
      {''.join(body)}
    </td></tr>

    <!-- FOOTER -->
    <tr><td class="px bg-soft" align="center" style="background:#F9FAFB;border-radius:0 0 20px 20px;border-top:1px solid #E5E7EB;padding:24px 36px">
      <div class="t-sub" style="font:600 12px/18px {FONT};color:#6B7280">
        Reviewed {len(emails)} email{'' if len(emails) == 1 else 's'} from the last {lookback_hours} hours &middot; Next briefing at {next_brief}
      </div>
      <div class="t-sub" style="font:400 11px/16px {FONT};color:#9CA3AF;padding-top:8px">
        Triaged by Gemini AI &middot; Delivered by your GitHub agent &middot; Your mail is never marked as read
      </div>
    </td></tr>

  </table>
</td></tr></table>
</body></html>"""
