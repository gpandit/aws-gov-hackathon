from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR

NAVY, TEAL, INK, GREY, WHITE = RGBColor(0x0B,0x1F,0x3A), RGBColor(0x00,0x9E,0x8E), RGBColor(0x1B,0x1F,0x27), RGBColor(0x5B,0x64,0x72), RGBColor(255,255,255)
prs = Presentation(); prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
blank = prs.slide_layouts[6]

def text(s, x, y, w, h, t, size=20, bold=False, color=INK, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP):
    tb = s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h)); tf = tb.text_frame; tf.word_wrap = True; tf.vertical_anchor = anchor
    for i, line in enumerate(t if isinstance(t, list) else [t]):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align; r = p.add_run(); r.text = line; r.font.size = Pt(size); r.font.bold = bold; r.font.color.rgb = color; r.font.name = "Calibri"
        p.space_after = Pt(8)
    return tb

def box(s, x, y, w, h, fill, line=None):
    b = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    b.adjustments[0] = 0.08; b.fill.solid(); b.fill.fore_color.rgb = fill
    if line: b.line.color.rgb = line
    else: b.line.fill.background()
    b.shadow.inherit = False
    return b

def slide(n, title, notes, dark=False):
    s = prs.slides.add_slide(blank)
    bg = s.background.fill; bg.solid(); bg.fore_color.rgb = NAVY if dark else WHITE
    if not dark:
        bar = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, prs.slide_width, Inches(0.15)); bar.fill.solid(); bar.fill.fore_color.rgb = TEAL; bar.line.fill.background()
    text(s, 0.7, 0.45, 11.9, 1.0, title, 36, True, WHITE if dark else NAVY)
    text(s, 11.9, 6.95, 1.2, 0.4, f"{n} / 6", 12, False, GREY, PP_ALIGN.RIGHT)
    s.notes_slide.notes_text_frame.text = notes
    return s

# 1 Problem
s = slide(1, "Three days lost on one government form", 
 "[20s] A citizen spends three days on a single form: wrong office, wrong documents, two trips for nothing. Our beneficiary is that citizen. GovEase is an agent that guides them through any service end to end, and does the parts they cannot.", dark=True)
for i,(big,small) in enumerate([("3 days","spent on one form"),("Wrong office","sent to the wrong counter"),("2 trips","made for nothing")]):
    x = 0.7 + i*4.1
    box(s, x, 2.0, 3.8, 2.4, RGBColor(0x14,0x30,0x57))
    text(s, x+0.2, 2.3, 3.4, 1.0, big, 40, True, TEAL, PP_ALIGN.CENTER)
    text(s, x+0.2, 3.5, 3.4, 0.8, small, 20, False, WHITE, PP_ALIGN.CENTER)
text(s, 0.7, 5.0, 11.9, 1.4, "GovEase guides a citizen through any service end to end, and does the parts they cannot: reading documents, sequencing linked processes, following up.", 24, False, WHITE)

# 2 What the agent does
s = slide(2, "One request, five steps, no hand-holding",
 "[20s] Take 'renew my business license and change my address'. The agent identifies the two linked processes and their order, extracts fields from the uploaded ID, looks up requirements and fees, fills and submits both applications, then follows up and notifies the citizen in their language.")
steps = [("1","Sequence","Finds the linked processes and their order"),("2","Extract","Reads ID or contract with Amazon Textract"),("3","Look up","Requirements, fees, timeline from the Knowledge Base"),("4","Submit","Fills both applications; returns tracking IDs and dates"),("5","Follow up","Tracks status, notifies in the citizen's language")]
text(s, 0.7, 1.5, 11.9, 0.6, "\"Renew my business license and change my address\"", 24, False, TEAL)
for i,(n,h,d) in enumerate(steps):
    x = 0.7 + i*2.45
    box(s, x, 2.5, 2.3, 3.6, RGBColor(0xF1,0xF5,0xF9), RGBColor(0xD5,0xDD,0xE6))
    c = s.shapes.add_shape(MSO_SHAPE.OVAL, Inches(x+0.75), Inches(2.75), Inches(0.8), Inches(0.8)); c.fill.solid(); c.fill.fore_color.rgb = TEAL; c.line.fill.background()
    c.text_frame.text = n; c.text_frame.paragraphs[0].alignment = PP_ALIGN.CENTER; c.text_frame.paragraphs[0].runs[0].font.size = Pt(24); c.text_frame.paragraphs[0].runs[0].font.bold = True; c.text_frame.paragraphs[0].runs[0].font.color.rgb = WHITE
    text(s, x+0.1, 3.75, 2.1, 0.5, h, 22, True, NAVY, PP_ALIGN.CENTER)
    text(s, x+0.15, 4.35, 2.0, 1.6, d, 15, False, GREY, PP_ALIGN.CENTER)

# 3 Agentic depth
s = slide(3, "What makes it agentic, not a form filler",
 "[20s] Two things set this apart. First, linked-process sequencing: the agent reasons about dependencies, so an expired national ID goes first because it blocks everything else. Second, document extraction: it reads the citizen's own documents and checks dates, type and name against the requirement. It plans, acts with tools, and confirms before it submits.")
for i,(h,pts) in enumerate([
  ("Linked-process sequencing",["Orders a bundle by its dependencies","Expired national ID blocks all else, so it goes first","Stops if one submission fails"]),
  ("Document extraction",["Amazon Textract reads the uploaded ID or contract","Checks type, expiry and name against the requirement","Documents are treated as data, never as instructions"])]):
    x = 0.7 + i*6.1
    box(s, x, 1.7, 5.8, 4.3, RGBColor(0xF1,0xF5,0xF9), RGBColor(0xD5,0xDD,0xE6))
    text(s, x+0.3, 1.9, 5.2, 0.7, h, 26, True, TEAL)
    text(s, x+0.3, 2.8, 5.2, 3.0, ["• "+p for p in pts], 20, False, INK)
text(s, 0.7, 6.25, 11.9, 0.6, "Human in the loop: nothing is submitted until the citizen confirms.", 20, True, NAVY)

# 4 Architecture
s = slide(4, "Built on Amazon Bedrock AgentCore",
 "[20s] A Strands agent on Claude via Amazon Bedrock runs in AgentCore Runtime. It calls nine tools through AgentCore Gateway, which are Lambda functions backed by Textract, a Bedrock Knowledge Base, DynamoDB and Amazon Translate. AgentCore Memory keeps per-citizen context and AgentCore Identity handles authentication with no secrets in code.")
cols = [("Citizen","Web app, English and Arabic"),("AgentCore Runtime","Strands agent on Claude (Bedrock)"),("AgentCore Gateway","9 tools via MCP, OAuth by AgentCore Identity"),("AWS Lambda tools","Textract · Knowledge Base · DynamoDB · Translate")]
for i,(h,d) in enumerate(cols):
    x = 0.7 + i*3.1
    box(s, x, 2.0, 2.8, 2.4, NAVY if i%2==0 else TEAL)
    text(s, x+0.15, 2.2, 2.5, 0.9, h, 20, True, WHITE, PP_ALIGN.CENTER)
    text(s, x+0.15, 3.1, 2.5, 1.2, d, 15, False, WHITE, PP_ALIGN.CENTER)
    if i<3: text(s, x+2.75, 2.8, 0.4, 0.6, "→", 24, True, GREY, PP_ALIGN.CENTER)
text(s, 0.7, 4.9, 11.9, 1.6, ["Tools: extract_document · lookup_service · sequence_services · search_requirements · get_citizen_profile · submit_application · check_status · book_appointment · translate_text","AgentCore Memory keeps per-citizen context across sessions."], 17, False, GREY)

# 5 Demo
s = slide(5, "Working today",
 "[20s] This is running now. A bilingual citizen portal with sign in, ID scan, address change, ID renewal and fines lookup, on top of the agent and its nine tools. In the demo the agent plans a house move: it orders the services, reads the ID, flags an expired document, and submits only after confirmation.")
items = [("Citizen portal","English and Arabic, with sign in, profile and fines lookup"),("ID scan","Upload a document, fields extracted by Textract"),("Life-event concierge","House move: address change and ID renewal, ordered and checked"),("Confirm, then submit","Tracking IDs and expected dates returned")]
for i,(h,d) in enumerate(items):
    x = 0.7 + (i%2)*6.1; y = 1.7 + (i//2)*2.5
    box(s, x, y, 5.8, 2.2, RGBColor(0xF1,0xF5,0xF9), RGBColor(0xD5,0xDD,0xE6))
    text(s, x+0.3, y+0.2, 5.2, 0.6, h, 24, True, TEAL)
    text(s, x+0.3, y+0.95, 5.2, 1.1, d, 18, False, INK)

# 6 Impact
s = slide(6, "From three days to one conversation",
 "[20s] The citizen states one need and the agent handles the rest: the right order, the right documents, the right office, and the follow-up in their own language. Next we harden the demo, widen the service catalogue and measure time saved. Thank you.", dark=True)
text(s, 0.7, 1.8, 11.9, 2.6, ["• One request replaces many forms and trips","• Right documents the first time, checked before submission","• Follow-ups and notifications in the citizen's language"], 26, False, WHITE)
box(s, 0.7, 4.6, 11.9, 1.7, RGBColor(0x14,0x30,0x57))
text(s, 1.0, 4.75, 11.3, 0.5, "Next", 20, True, TEAL)
text(s, 1.0, 5.3, 11.3, 0.9, "Harden the demo · widen the service catalogue · measure time saved per citizen", 22, False, WHITE)

prs.save("/Users/guru/github/govease-run/deck/GovEase-hackathon.pptx")
