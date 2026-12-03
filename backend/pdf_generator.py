import io
import os
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Flowable, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


_FONT_REGULAR = "Times-Roman"
_FONT_BOLD = "Times-Bold"
_FONT_SANS_BOLD = "Helvetica-Bold"
_HAS_RUPEE_GLYPH = False


def _register_fonts():
    global _FONT_REGULAR, _FONT_BOLD, _FONT_SANS_BOLD, _HAS_RUPEE_GLYPH
    serif_reg = "/usr/share/fonts/truetype/freefont/FreeSerif.ttf"
    serif_bold = "/usr/share/fonts/truetype/freefont/FreeSerifBold.ttf"
    sans_bold = "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf"
    if os.path.exists(serif_reg) and os.path.exists(serif_bold):
        if "FreeSerif" not in pdfmetrics.getRegisteredFontNames():
            pdfmetrics.registerFont(TTFont("FreeSerif", serif_reg))
        if "FreeSerifBold" not in pdfmetrics.getRegisteredFontNames():
            pdfmetrics.registerFont(TTFont("FreeSerifBold", serif_bold))
        _FONT_REGULAR = "FreeSerif"
        _FONT_BOLD = "FreeSerifBold"
        _HAS_RUPEE_GLYPH = True
    if os.path.exists(sans_bold):
        if "FreeSansBold" not in pdfmetrics.getRegisteredFontNames():
            pdfmetrics.registerFont(TTFont("FreeSansBold", sans_bold))
        _FONT_SANS_BOLD = "FreeSansBold"


class VerticalHeaderText(Flowable):
    """Draws rotated 90-degree bottom-to-top header text inside a table cell."""

    def __init__(self, lines, width, height, font_name, font_size=7.5):
        super().__init__()
        self.lines = lines
        self.width = width
        self.height = height
        self.font_name = font_name
        self.font_size = font_size

    def wrap(self, availWidth, availHeight):
        return self.width, self.height

    def draw(self):
        c = self.canv
        c.saveState()
        c.setFont(self.font_name, self.font_size)
        # Rotate 90 deg CCW so text reads bottom-to-top, centered in cell
        line_spacing = self.font_size + 1.8
        total_text_width = len(self.lines) * line_spacing
        start_x = (self.width - total_text_width) / 2.0 + self.font_size * 0.8
        center_y = self.height / 2.0
        for idx, line in enumerate(self.lines):
            c.saveState()
            x_pos = start_x + idx * line_spacing
            c.translate(x_pos, center_y)
            c.rotate(90)
            c.drawCentredString(0, 0, line)
            c.restoreState()
        c.restoreState()


class BottomCertificationBlock(Flowable):
    """Draws the official certification, receipt, and signature boxes matching the reference form."""

    def __init__(self, bill, width, font_reg, font_bold, rupee_sym):
        super().__init__()
        self.bill = bill
        self.width = width
        self.height = 128
        self.font_reg = font_reg
        self.font_bold = font_bold
        self.rupee_sym = rupee_sym

    def wrap(self, availWidth, availHeight):
        return self.width, self.height

    def _draw_dotted_field(self, c, label_before, value, x, y, field_width):
        c.setFont(self.font_reg, 8)
        c.drawString(x, y, label_before)
        lw = c.stringWidth(label_before, self.font_reg, 8)
        fx = x + lw + 2
        if value:
            c.setFont(self.font_bold, 8)
            c.drawString(fx + 2, y + 1, str(value)[:38])
        c.setLineWidth(0.5)
        c.setDash(1, 1.5)
        c.line(fx, y - 1.5, fx + field_width, y - 1.5)
        c.setDash()
        return fx + field_width + 4

    def draw(self):
        c = self.canv
        b = self.bill
        y = self.height - 11

        # Line 1: Certified that I have performed journey from ... to ... by ... and
        x = 2
        x = self._draw_dotted_field(c, "Certified that I have performed journey from", b.get("performed_from_1", ""), x, y, 165)
        x = self._draw_dotted_field(c, "to", b.get("performed_to_1", ""), x, y, 165)
        x = self._draw_dotted_field(c, "by", b.get("performed_by_1", ""), x, y, 110)
        c.setFont(self.font_reg, 8)
        c.drawString(x, y, "and")

        # Line 2: From ... to ... by ...
        y -= 13
        x = 2
        x = self._draw_dotted_field(c, "From", b.get("performed_from_2", ""), x, y, 145)
        x = self._draw_dotted_field(c, "to", b.get("performed_to_2", ""), x, y, 145)
        self._draw_dotted_field(c, "by", b.get("performed_by_2", ""), x, y, 130)

        # Line 3: Certified that I will perform journey from ... to ... by ... and
        y -= 14
        x = 2
        x = self._draw_dotted_field(c, "Certified that I will perform journey from", b.get("will_perform_from_1", ""), x, y, 165)
        x = self._draw_dotted_field(c, "to", b.get("will_perform_to_1", ""), x, y, 165)
        x = self._draw_dotted_field(c, "by", b.get("will_perform_by_1", ""), x, y, 110)
        c.setFont(self.font_reg, 8)
        c.drawString(x, y, "and")

        # Line 4: From ... to ... by ...
        y -= 13
        x = 2
        x = self._draw_dotted_field(c, "From", b.get("will_perform_from_2", ""), x, y, 145)
        x = self._draw_dotted_field(c, "to", b.get("will_perform_to_2", ""), x, y, 145)
        self._draw_dotted_field(c, "by", b.get("will_perform_by_2", ""), x, y, 130)

        # Receipt section (left) and Signature of the Officer box (right)
        y -= 18
        c.setFont(self.font_reg, 8)
        c.drawString(2, y, "Received from the Joint Director, State Institute of Technical Teachers Training &")

        y -= 12
        payable_val = b.get("final_payable_amount")
        if payable_val is None or payable_val == "":
            payable_val = b.get("grand_total") or 0
        amt_str = f"{float(payable_val):.2f}"
        words_str = b.get("amount_in_words") or ""
        x = 2
        lead = f"Research, Kalamassery An amount of {self.rupee_sym} "
        c.setFont(self.font_reg, 8)
        c.drawString(x, y, lead)
        x += c.stringWidth(lead, self.font_reg, 8)
        c.setFont(self.font_bold, 8)
        c.drawString(x + 2, y + 1, amt_str)
        c.setDash(1, 1.5)
        c.line(x, y - 1.5, x + 65, y - 1.5)
        c.setDash()
        x += 67
        c.setFont(self.font_reg, 8)
        c.drawString(x, y, "/- (Rupees")
        x += c.stringWidth("/- (Rupees", self.font_reg, 8) + 4
        c.setFont(self.font_bold, 8)
        if len(words_str) > 38 and " " in words_str[:39]:
            first_words, rest_words = words_str[:39].rsplit(" ", 1)
            rest_words = (rest_words + words_str[39:]).strip()
        else:
            first_words = words_str[:38]
            rest_words = words_str[38:].strip()
        c.drawString(x + 2, y + 1, first_words)
        c.setDash(1, 1.5)
        c.line(x, y - 1.5, 420, y - 1.5)
        c.setDash()

        # Signature of the Officer box on the right
        c.setFont(self.font_bold, 8)
        c.drawString(438, y - 1, "Signature of the Officer:")
        c.setLineWidth(0.7)
        c.rect(538, y - 6, 175, 22)

        y -= 13
        c.setFont(self.font_bold, 8)
        if rest_words:
            c.drawString(4, y + 1, rest_words[:65])
        c.setDash(1, 1.5)
        c.line(2, y - 1.5, 345, y - 1.5)
        c.setDash()
        c.setFont(self.font_reg, 8)
        c.drawString(348, y, "only) being")

        y -= 12
        c.setFont(self.font_reg, 8)
        c.drawString(2, y, "My TA & DA for attending the Faculty Development Programme mentioned above.")

        # Bottom row: Teacher Signature box (left) and Signature of Joint Director (right)
        y -= 19
        c.setFont(self.font_bold, 8.5)
        c.drawString(2, y, "Signature:")
        c.setLineWidth(0.7)
        c.rect(52, y - 5, 200, 20)

        c.drawString(438, y, "Signature of Joint Director:")
        if b.get("bill_number"):
            c.setFont(self.font_reg, 7)
            c.drawRightString(self.width - 2, y, f"Bill No: {b['bill_number']}  |  Status: {str(b.get('status', '')).upper()}")


def _fmt_date_dmy(date_str):
    if not date_str:
        return ""
    parts = str(date_str).split("-")
    if len(parts) == 3:
        return f"{parts[2]}-{parts[1]}-{parts[0]}"
    return str(date_str)


def generate_ta_bill_pdf(bill: dict) -> io.BytesIO:
    """Generate an A4 Landscape PDF closely matching the official SITTTR TA/DA bill form."""
    _register_fonts()
    rupee_sym = "₹" if _HAS_RUPEE_GLYPH else "Rs."

    buffer = io.BytesIO()
    page_w, page_h = landscape(A4)
    left_margin = 22
    right_margin = 22
    usable_w = page_w - left_margin - right_margin  # ~797.89 pt

    doc = SimpleDocTemplate(
        buffer,
        pagesize=landscape(A4),
        leftMargin=left_margin,
        rightMargin=right_margin,
        topMargin=14,
        bottomMargin=12,
        title=f"TA/DA Bill - {bill.get('bill_number', '')}",
    )

    p_title = ParagraphStyle(
        "OfficialTitle",
        fontName=_FONT_SANS_BOLD,
        fontSize=11,
        leading=13,
        alignment=TA_CENTER,
    )
    p_cell = ParagraphStyle(
        "CellText",
        fontName=_FONT_REGULAR,
        fontSize=7.4,
        leading=9.2,
        alignment=TA_LEFT,
    )
    p_cell_center = ParagraphStyle(
        "CellCenter",
        fontName=_FONT_REGULAR,
        fontSize=7.4,
        leading=9.2,
        alignment=TA_CENTER,
    )
    p_cell_right = ParagraphStyle(
        "CellRight",
        fontName=_FONT_REGULAR,
        fontSize=7.4,
        leading=9.2,
        alignment=TA_RIGHT,
    )
    p_cell_bold_right = ParagraphStyle(
        "CellBoldRight",
        fontName=_FONT_BOLD,
        fontSize=7.6,
        leading=9.2,
        alignment=TA_RIGHT,
    )
    p_hdr = ParagraphStyle(
        "HdrText",
        fontName=_FONT_BOLD,
        fontSize=8,
        leading=10,
        alignment=TA_CENTER,
    )
    p_meta = ParagraphStyle(
        "MetaText",
        fontName=_FONT_REGULAR,
        fontSize=7.8,
        leading=10,
        alignment=TA_LEFT,
    )

    story = []

    # 1. Institution Header
    story.append(Paragraph("STATE INSTITUTE OF TECHNICAL TEACHERS TRAINING &amp; RESEARCH, KALAMASSERY", p_title))
    story.append(Spacer(1, 2))

    # 2. Course Title & Course Code line directly above box
    course_tbl = Table(
        [[
            Paragraph(f"<b>Course Title:</b> {bill.get('course_title', '')}", p_meta),
            Paragraph(f"<b>Course Code:</b> {bill.get('course_code', '')}", p_meta),
        ]],
        colWidths=[usable_w * 0.72, usable_w * 0.28],
    )
    course_tbl.setStyle(TableStyle([
        ("LEFTPADDING", (0, 0), (-1, -1), 2),
        ("RIGHTPADDING", (0, 0), (-1, -1), 2),
        ("TOPPADDING", (0, 0), (-1, -1), 1),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
    ]))
    story.append(course_tbl)

    # 3. Teacher Details Header Box (4 columns matching reference image)
    bp = f"{rupee_sym} {float(bill.get('basic_pay') or 0):,.2f}" if bill.get("basic_pay") else ""
    alw = f"{rupee_sym} {float(bill.get('allowance') or 0):,.2f}" if bill.get("allowance") else ""
    meta_data = [
        [
            Paragraph(f"<b>Head Quarters:</b><br/>{bill.get('head_quarters', '')}", p_meta),
            Paragraph(f"<b>Name in Capital letters:</b> {bill.get('name_capital', '')}", p_meta),
            Paragraph(f"<b>Basic Pay:</b> {bp}", p_meta),
            Paragraph(f"<b>Allowance:</b> {alw}", p_meta),
        ],
        [
            "",
            Paragraph(f"<b>Designation:</b> {bill.get('designation', '')}", p_meta),
            Paragraph(f"<b>A/C No. &amp; IFSC Code:</b> {bill.get('ac_ifsc', '')}", p_meta),
            "",
        ],
        [
            "",
            Paragraph(f"<b>Address:</b> {bill.get('address', '')}", p_meta),
            Paragraph(f"<b>Bank/Branch :</b> {bill.get('bank_branch', '')}", p_meta),
            "",
        ],
    ]
    meta_tbl = Table(
        meta_data,
        colWidths=[usable_w * 0.21, usable_w * 0.34, usable_w * 0.27, usable_w * 0.18],
    )
    meta_tbl.setStyle(TableStyle([
        ("BOX", (0, 0), (-1, -1), 0.75, colors.black),
        ("SPAN", (0, 0), (0, 2)),
        ("SPAN", (3, 0), (3, 2)),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 2),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
    ]))
    story.append(meta_tbl)

    # 4. 14-Column Main Table
    col_widths = [72, 48, 34, 72, 48, 34, 38, 58, 46, 48, 46, 52, 115, usable_w - 711]
    vert_hdr_h = 46

    header_row_1 = [
        Paragraph("Departure", p_hdr), "", "",
        Paragraph("Arrival", p_hdr), "", "",
        VerticalHeaderText(["Distance", "(KM)"], col_widths[6], vert_hdr_h, _FONT_BOLD, 7.3),
        VerticalHeaderText(["Mode of", "Journey", "Rail/Road"], col_widths[7], vert_hdr_h, _FONT_BOLD, 7.0),
        VerticalHeaderText(["Fare (Rs)"], col_widths[8], vert_hdr_h, _FONT_BOLD, 7.3),
        VerticalHeaderText(["Incidental", "Expenses", "(Rs)"], col_widths[9], vert_hdr_h, _FONT_BOLD, 7.0),
        VerticalHeaderText(["DA for", "halt (Rs)"], col_widths[10], vert_hdr_h, _FONT_BOLD, 7.2),
        VerticalHeaderText(["Total", "Amount", "(Rs)"], col_widths[11], vert_hdr_h, _FONT_BOLD, 7.1),
        VerticalHeaderText(["Purpose of", "Journey"], col_widths[12], vert_hdr_h, _FONT_BOLD, 7.3),
        VerticalHeaderText(["Remarks"], col_widths[13], vert_hdr_h, _FONT_BOLD, 7.3),
    ]
    header_row_2 = [
        Paragraph("Station", p_hdr),
        Paragraph("Date", p_hdr),
        Paragraph("Time", p_hdr),
        Paragraph("Station", p_hdr),
        Paragraph("Date", p_hdr),
        Paragraph("Time", p_hdr),
        "", "", "", "", "", "", "", "",
    ]
    header_row_3 = [Paragraph(str(i), p_hdr) for i in range(1, 15)]

    table_rows = [header_row_1, header_row_2, header_row_3]
    journeys = bill.get("journeys") or []
    min_display_rows = 10

    for j in journeys:
        mode_text = j.get("mode_of_journey", "")
        nj = float(j.get("no_of_journeys") or 1)
        if nj > 1:
            mode_text = f"{mode_text} (x{nj:g})"
        if j.get("trip_type") == "round_trip":
            mode_text = f"{mode_text} (RT x2)"
        table_rows.append([
            Paragraph(j.get("departure_station", ""), p_cell),
            Paragraph(_fmt_date_dmy(j.get("departure_date", "")), p_cell_center),
            Paragraph(j.get("departure_time", ""), p_cell_center),
            Paragraph(j.get("arrival_station", ""), p_cell),
            Paragraph(_fmt_date_dmy(j.get("arrival_date", "")), p_cell_center),
            Paragraph(j.get("arrival_time", ""), p_cell_center),
            Paragraph(f"{float(j.get('distance_km') or 0):.2f}", p_cell_right),
            Paragraph(mode_text, p_cell_center),
            Paragraph(f"{float(j.get('fare_amount') or 0):.2f}", p_cell_right),
            Paragraph(f"{float(j.get('incidental_expenses') or 0):.2f}", p_cell_right),
            Paragraph(f"{float(j.get('da_for_halt') or 0):.2f}", p_cell_right),
            Paragraph(f"{float(j.get('total_amount') or 0):.2f}", p_cell_bold_right),
            Paragraph(j.get("purpose_of_journey", ""), p_cell),
            Paragraph(j.get("remarks", ""), p_cell),
        ])

    for _ in range(max(0, min_display_rows - len(journeys))):
        table_rows.append([""] * 14)

    # TOTAL row
    total_row = [
        Paragraph("<b>TOTAL</b>", p_cell),
        "", "", "", "", "",
        Paragraph(f"<b>{float(bill.get('total_distance') or 0):.2f}</b>", p_cell_bold_right),
        "",
        Paragraph(f"<b>{float(bill.get('total_fare') or 0):.2f}</b>", p_cell_bold_right),
        Paragraph(f"<b>{float(bill.get('total_incidental') or 0):.2f}</b>", p_cell_bold_right),
        Paragraph(f"<b>{float(bill.get('total_da') or 0):.2f}</b>", p_cell_bold_right),
        Paragraph(f"<b>{float(bill.get('grand_total') or 0):.2f}</b>", p_cell_bold_right),
        "", "",
    ]
    table_rows.append(total_row)

    empty_pad_count = max(0, min_display_rows - len(journeys))
    row_heights = [16, 36, 13] + [None] * len(journeys) + [16] * empty_pad_count + [17]
    # Keep header rows repeating if multi-page overflow ever happens
    main_tbl = Table(table_rows, colWidths=col_widths, rowHeights=row_heights, repeatRows=3)

    style_cmds = [
        ("GRID", (0, 0), (-1, -1), 0.6, colors.black),
        ("BOX", (0, 0), (-1, -1), 0.8, colors.black),
        ("SPAN", (0, 0), (2, 0)),  # Departure
        ("SPAN", (3, 0), (5, 0)),  # Arrival
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 2.5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 2.5),
        ("TOPPADDING", (0, 0), (-1, -1), 1.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 1.5),
    ]
    for c_idx in range(6, 14):
        style_cmds.append(("SPAN", (c_idx, 0), (c_idx, 1)))
        style_cmds.append(("LEFTPADDING", (c_idx, 0), (c_idx, 1), 0))
        style_cmds.append(("RIGHTPADDING", (c_idx, 0), (c_idx, 1), 0))
        style_cmds.append(("TOPPADDING", (c_idx, 0), (c_idx, 1), 0))
        style_cmds.append(("BOTTOMPADDING", (c_idx, 0), (c_idx, 1), 0))

    main_tbl.setStyle(TableStyle(style_cmds))
    story.append(main_tbl)

    other_allow = float(bill.get("other_allowances") or 0)
    ded_amt = float(bill.get("deductions") or 0)
    if other_allow > 0 or ded_amt > 0:
        final_pay = float(bill.get("final_payable_amount") or bill.get("grand_total") or 0)
        story.append(Spacer(1, 2))
        story.append(
            Paragraph(
                f"<b>Travel Total:</b> {rupee_sym} {float(bill.get('grand_total') or 0):.2f} &nbsp;|&nbsp; "
                f"<b>Other Allowances:</b> +{rupee_sym} {other_allow:.2f} &nbsp;|&nbsp; "
                f"<b>Deductions:</b> -{rupee_sym} {ded_amt:.2f} &nbsp;|&nbsp; "
                f"<b>Final Payable:</b> {rupee_sym} {final_pay:.2f}",
                p_meta,
            )
        )

    story.append(Spacer(1, 4))

    # 5. Bottom Certification & Signatures
    story.append(BottomCertificationBlock(bill, usable_w, _FONT_REGULAR, _FONT_BOLD, rupee_sym))

    doc.build(story)
    buffer.seek(0)
    return buffer
