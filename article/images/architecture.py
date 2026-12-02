"""Draw the architecture diagram for the Ambassador article.

usage: python3 article/images/architecture.py  ->  article/images/architecture.png
Solid white background so it reads the same in light and dark mode.
"""

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

W, H = 1600, 900
FONT = "/usr/share/fonts/truetype/roboto/unhinted/RobotoTTF/Roboto-{}.ttf"
INK = (32, 33, 36)
GREY = (95, 99, 104)
BLUE = (26, 115, 232)
BLUE_BG = (232, 240, 254)
GREEN_BG = (230, 244, 234)
GREEN = (24, 128, 56)
YELLOW_BG = (254, 247, 224)
YELLOW = (227, 116, 0)


def font(weight, size):
    return ImageFont.truetype(FONT.format(weight), size)


img = Image.new("RGB", (W, H), "white")
d = ImageDraw.Draw(img)


def box(x, y, w, h, title, lines, fill, edge):
    d.rounded_rectangle((x, y, x + w, y + h), 18, fill=fill, outline=edge, width=4)
    d.text((x + 24, y + 18), title, font=font("Bold", 30), fill=INK)
    for i, line in enumerate(lines):
        d.text((x + 24, y + 62 + i * 32), line, font=font("Regular", 24), fill=GREY)
    return (x, y, w, h)


def arrow(x1, y1, x2, y2, label=None, label_xy=None):
    d.line((x1, y1, x2, y2), fill=INK, width=4)
    # arrowhead pointing at (x2, y2), for horizontal or vertical lines
    if x1 == x2:
        s = 1 if y2 > y1 else -1
        d.polygon([(x2, y2), (x2 - 11, y2 - 20 * s), (x2 + 11, y2 - 20 * s)], fill=INK)
    else:
        s = 1 if x2 > x1 else -1
        d.polygon([(x2, y2), (x2 - 20 * s, y2 - 11), (x2 - 20 * s, y2 + 11)], fill=INK)
    if label:
        d.text(label_xy, label, font=font("Medium", 22), fill=BLUE)


d.text((60, 40), "A multi-agent system over A2A on Cloud Run", font=font("Bold", 40), fill=INK)

box(60, 300, 300, 170, "Web app", ["course-creator", "Cloud Run, public"], YELLOW_BG, YELLOW)
box(
    480,
    250,
    480,
    270,
    "Orchestrator",
    [
        "Cloud Run, authenticated",
        "SequentialAgent:",
        "  research_loop (LoopAgent,",
        "    up to 3 rounds)",
        "  then content_builder",
    ],
    BLUE_BG,
    BLUE,
)
box(1110, 130, 430, 150, "Researcher", ["Cloud Run, authenticated", "google_search tool"], GREEN_BG, GREEN)
box(1110, 330, 430, 150, "Judge", ["Cloud Run, authenticated", "pass/fail JSON (output_schema)"], GREEN_BG, GREEN)
box(1110, 530, 430, 150, "Content builder", ["Cloud Run, authenticated", "writes the course"], GREEN_BG, GREEN)
d.rounded_rectangle((480, 740, 1540, 840), 18, fill=(241, 243, 244), outline=GREY, width=3)
d.text((510, 760), "Gemini on Vertex AI", font=font("Bold", 30), fill=INK)
d.text((510, 800), "gemini-3-flash-preview, called by the researcher, judge, and content builder", font=font("Regular", 24), fill=GREY)

arrow(360, 385, 480, 385)
d.text((372, 345), "SSE", font=font("Medium", 22), fill=BLUE)
d.line((960, 385, 1035, 385), fill=INK, width=4)
d.line((1035, 205, 1035, 605), fill=INK, width=4)
for y in (205, 405, 605):
    arrow(1035, y, 1110, y)
d.text((1110, 690), "A2A 1.0 + Google ID token", font=font("Medium", 22), fill=BLUE)
# only the three remote agents call the model; the orchestrator's agents have none
for y in (205, 405, 605):
    d.line((1540, y, 1575, y), fill=INK, width=4)
d.line((1575, 205, 1575, 790), fill=INK, width=4)
arrow(1575, 790, 1540, 790)

out = Path(__file__).with_name("architecture.png")
img.save(out, optimize=True)
print(out)
