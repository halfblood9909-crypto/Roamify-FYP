"""Render immutable server snapshots; no provider calls, files or remote assets."""
from html import escape
from io import BytesIO
import re

from reportlab.lib import colors
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, KeepTogether

INK = colors.HexColor('#173d31')
MUTED = colors.HexColor('#51665d')
PAPER = colors.HexColor('#eef4ed')
NOTICE = 'DEMO ESTIMATE - NO PAYMENT COLLECTED - NO SUPPLIER BOOKING'


def text(value):
    # Paragraph markup is deliberately not accepted from catalog or stored fields.
    value = str(value).translate(str.maketrans({'—':'-', '–':'-', '→':'to', '’':"'", '‘':"'", '“':'"', '”':'"', '×':'x'}))
    return escape(re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f]', '', value))


def render_pdf(plan, *, reference, receipt=None):
    buffer = BytesIO()
    body = ParagraphStyle('body', fontName='Helvetica', fontSize=10, leading=15, textColor=INK, spaceAfter=7)
    small = ParagraphStyle('small', parent=body, fontSize=8, leading=12, textColor=MUTED)
    title = ParagraphStyle('title', parent=body, fontName='Helvetica-Bold', fontSize=28, leading=33, spaceAfter=12)
    heading = ParagraphStyle('heading', parent=body, fontName='Helvetica-Bold', fontSize=14, leading=20, spaceBefore=12, keepWithNext=True)
    amount = ParagraphStyle('amount', parent=body, alignment=TA_RIGHT, fontName='Helvetica-Bold')
    p = lambda value, style=body: Paragraph(text(value), style)
    money = lambda n: f'PKR {n:,}'
    trip = plan['trip']
    story = [p('roamify / OPEN HORIZONS', small), p('Demo receipt' if receipt else 'Your travel itinerary', title),
             p(NOTICE, small), p(trip['destination'], heading),
             p(f"{trip['start_date']} to {trip['end_date']} | {trip['people']} travellers | {plan['rooms']} rooms | {plan['nights']} nights"),
             p('Reference: '+reference, small)]
    if plan.get('recommendation_tier'):
        story += [p('Selected cost band: '+plan['recommendation_tier'].title(),small)]
    if receipt:
        story += [p('Issued: '+receipt['issued_at']+' | original saved snapshot', small)]
    story += [p(plan['notice'], small), p('Accommodation and return transport', heading),
              p(plan['hotel']['name']), p(plan['transport']['name']),
              p('Return transport estimate from Islamabad. Seats, schedules, room availability and supplier charges are not confirmed.', small),
              p('Original group estimate', heading)]
    rows = [[p(name.title()), p(money(value), amount)] for name,value in plan['costs'].items()]
    rows += [[p('TOTAL - SAMPLE PRICES'), p(money(plan['total']), amount)]]
    table = Table(rows, colWidths=[112*mm, 54*mm], hAlign='LEFT')
    table.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,-1),PAPER), ('VALIGN',(0,0),(-1,-1),'TOP'),
                              ('LEFTPADDING',(0,0),(-1,-1),10), ('RIGHTPADDING',(0,0),(-1,-1),10),
                              ('TOPPADDING',(0,0),(-1,-1),6), ('BOTTOMPADDING',(0,0),(-1,-1),3),
                              ('LINEABOVE',(0,-1),(-1,-1),.7,INK)]))
    story += [table, Spacer(1,9), p(f"Budget: {money(trip['budget'])} | {money(abs(plan['remaining']))} {'remaining' if plan['within_budget'] else 'over budget'}", small),
              p('Local transfers and unlisted extras are excluded. This is not a supplier invoice or confirmed real trip price.',small)]
    if not receipt:
        generation = plan.get('generation',{})
        story += [p('Planning status: '+generation.get('status','unknown')+' | '+generation.get('message',''),small), p('Day-by-day plan',heading)]
        forecast = plan.get('forecast',{})
        days = {d['date']:d for d in forecast.get('days',[])}
        for day in plan['days']:
            weather = days.get(day['date'])
            block = [p(f"Day {day['day']} / {day['date']}",small), p(day['activity']['name'],heading),
                     p(day['note']), p('Sample activity fee: '+money(day['activity']['price'])+' / person',small)]
            if weather:
                rain = weather.get('precipitation_probability')
                block += [p(f"Weather: {weather['condition']} | {weather['low_c']:g} to {weather['high_c']:g} C | Rain chance: {'unknown' if rain is None else str(rain)+'%'}",small)]
            else:
                block += [p('Weather: no forecast available for this date.',small)]
            story += [KeepTogether(block), Spacer(1,6)]
        story += [p('Weather evidence',heading), p(forecast.get('message','Forecast unavailable.'),small),
                  p('Source: '+forecast.get('source','Open-Meteo')+' | Location: '+forecast.get('location','unknown'),small),
                  p('Observed: '+str(forecast.get('fetched_at') or 'not available')+' | Original snapshot, not a refreshed forecast.',small),
                  p('Check opening hours, travel times, road conditions and current supplier prices before travelling. Activities may repeat in demo inventory.',small)]

    def footer(canvas, doc):
        canvas.saveState()
        canvas.setStrokeColor(INK);canvas.line(21*mm,18*mm,A4[0]-21*mm,18*mm)
        canvas.setFont('Helvetica',7);canvas.setFillColor(MUTED)
        canvas.drawString(21*mm,13*mm,'Roamify | Demo estimate - no payment or booking')
        canvas.drawRightString(A4[0]-21*mm,13*mm,f'Page {doc.page}')
        canvas.restoreState()
    doc = SimpleDocTemplate(buffer,pagesize=A4,leftMargin=21*mm,rightMargin=21*mm,topMargin=20*mm,bottomMargin=25*mm,
                            title='Roamify demo receipt' if receipt else 'Roamify sample itinerary',author='Roamify')
    doc.build(story,onFirstPage=footer,onLaterPages=footer)
    return buffer.getvalue()
