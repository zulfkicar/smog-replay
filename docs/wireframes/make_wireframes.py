"""Generate lo-fi wireframes for the simplified Smog Replay site."""
import sys
from pathlib import Path
from xml.sax.saxutils import escape

OUT = Path(sys.argv[1])
OUT.mkdir(parents=True, exist_ok=True)
FONT = '-apple-system, system-ui, sans-serif'


class S:
    def __init__(self, w, h, comment):
        self.w, self.h, self.p = w, h, [f'<!-- {comment} -->']
        self.rect(0, 0, w, h)

    def rect(self, x, y, w, h, rx=0, fill=None, dash=False, stroke=None):
        a = f' fill="{fill}"' if fill else ''
        a += ' stroke-dasharray="6 4"' if dash else ''
        a += f' stroke="{stroke}"' if stroke else ''
        self.p.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}"{a}/>')

    def text(self, x, y, s, size=14, color='#000', anchor='start', bold=False):
        b = ' font-weight="600"' if bold else ''
        self.p.append(f'<text x="{x}" y="{y}" font-size="{size}" text-anchor="{anchor}" '
                      f'stroke="none" fill="{color}"{b}>{escape(s)}</text>')

    def line(self, x1, y1, x2, y2, color=None, dash=False):
        a = f' stroke="{color}"' if color else ''
        a += ' stroke-dasharray="6 4"' if dash else ''
        self.p.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}"{a}/>')

    def circle(self, cx, cy, r, fill=None):
        f = f' fill="{fill}"' if fill else ''
        self.p.append(f'<circle cx="{cx}" cy="{cy}" r="{r}"{f}/>')

    def button(self, x, y, w, h, label, filled=False, rx=4):
        self.rect(x, y, w, h, rx, fill='#000' if filled else None)
        self.text(x + w / 2, y + h / 2 + 5, label, 14, '#fff' if filled else '#000', 'middle')

    def search(self, x, y, w, label):
        self.rect(x, y, w, 48, 24)
        self.circle(x + 24, y + 22, 7)
        self.line(x + 29, y + 27, x + 35, y + 33)
        self.text(x + 48, y + 29, label, 14, '#666')

    def swatch(self, x, y, w, h, level):
        """Grey stand-in for the level colour; darker = worse. Hatched so it is not 'real' colour."""
        shade = {1: '#f2f2f2', 2: '#d9d9d9', 3: '#b3b3b3', 4: '#808080', 5: '#4d4d4d'}[level]
        self.rect(x, y, w, h, 4, fill=shade)

    def callout(self, x, y, n):
        self.p.append(f'<circle cx="{x}" cy="{y}" r="12" fill="#fff" stroke="#d33" stroke-dasharray="3 2"/>')
        self.text(x, y + 4, str(n), 12, '#d33', 'middle', True)

    def region(self, x, y, w, h):
        self.rect(x, y, w, h, 4, fill='none', dash=True, stroke='#d33')

    def chevron(self, x, y):
        self.p.append(f'<polyline points="{x},{y} {x+5},{y+5} {x+10},{y}" fill="none"/>')

    def chip(self, x, y, w, label):
        self.rect(x, y, w, 32, 16)
        self.text(x + 16, y + 21, label, 14)

    def save(self, name):
        body = '\n  '.join(self.p)
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}" height="{self.h}" '
               f'viewBox="0 0 {self.w} {self.h}" font-family="{FONT}" fill="#fff" '
               f'stroke="#000" stroke-width="1.5">\n  {body}\n</svg>\n')
        (OUT / name).write_text(svg, encoding='utf-8')


def phone_header(s, back=None):
    s.rect(0, 0, 375, 56)
    if back:
        s.text(16, 34, '‹ ' + back, 14)
    else:
        s.circle(28, 28, 8, fill='#000')
        s.text(44, 34, 'Smog Replay', 20, bold=True)
    s.text(359, 34, 'About', 14, anchor='end')


def scale_legend(s, x, y, w):
    labels = ['Good', 'Moderate', 'Unhealthy', 'Very unh.', 'Hazardous']
    cw = w / 5
    for i, l in enumerate(labels):
        s.swatch(x + i * cw, y, cw - 4, 16, i + 1)
        s.text(x + i * cw + (cw - 4) / 2, y + 32, l, 12, '#000', 'middle')


# ---------- 1. Home, phone ----------
s = S(375, 1416, 'Home · mobile 375 wide, full scroll height 1416 · populated state, Lahore selected')
phone_header(s); s.callout(352, 16, 1)

s.search(16, 72, 248, 'Lahore')
s.button(272, 72, 88, 48, '◎ Near me', rx=24)
s.callout(352, 70, 2)

# answer card
s.rect(16, 136, 344, 216, 8)
s.text(32, 168, 'LAHORE · RIGHT NOW', 12, '#666')
s.swatch(32, 184, 56, 56, 4)
s.text(104, 210, 'Very unhealthy', 28, bold=True)
s.text(104, 232, 'Smog is thick across the city today.', 14, '#666')
s.line(32, 264, 344, 264)
s.text(32, 288, '210 µg/m³ fine particles (PM2.5)', 14)
s.text(32, 308, 'About 14× the WHO daily safe level', 14, '#666')
s.text(32, 336, 'Updated Sat 5 Dec, 8:00 am', 12, '#666')
s.callout(352, 136, 3)

# advice
s.rect(16, 368, 344, 104, 8)
s.text(32, 396, 'What to do today', 14, bold=True)
s.text(32, 420, '• Avoid outdoor exercise', 14)
s.text(32, 440, '• Wear an N95 mask outside', 14)
s.text(32, 460, '• Keep windows closed', 14)
s.callout(352, 368, 4)

# next 3 days
s.text(16, 512, 'Next 3 days', 20, bold=True)
for i, (d, lvl, word) in enumerate([('Sun 6', 4, 'Very unh.'), ('Mon 7', 3, 'Unhealthy'), ('Tue 8', 3, 'Unhealthy')]):
    x = 16 + i * 120
    s.rect(x, 528, 104, 128, 8)
    s.text(x + 52, 556, d, 14, anchor='middle', bold=True)
    s.swatch(x + 28, 568, 48, 40, lvl)
    s.text(x + 52, 632, word, 14, anchor='middle')
    s.text(x + 52, 648, ['~230', '~170', '~150'][i] + ' µg/m³', 12, '#666', 'middle')
s.text(16, 680, 'Forecasts can be off on the worst days. How accurate? ›', 12, '#666')
s.callout(352, 512, 5)

# ask
s.rect(16, 704, 344, 152, 8)
s.text(32, 732, 'Ask about the air', 14, bold=True)
s.text(32, 752, 'Tap a question, or type your own', 12, '#666')
s.chip(32, 768, 232, 'Which cities are worst now?')
s.chip(32, 808, 248, 'Was yesterday\'s forecast right?')
s.text(344, 789, '›', 20, anchor='end')
s.callout(352, 704, 6)

# map
s.text(16, 904, 'Smog across Pakistan', 20, bold=True)
s.rect(16, 920, 344, 280, 8, fill='#e6e6e6')
s.text(188, 1056, 'Map · colour = smog level', 14, '#666', 'middle')
s.text(188, 1076, 'tap a place to see its level', 12, '#666', 'middle')
s.circle(264, 996, 6, fill='#000'); s.text(274, 1000, 'Lahore', 12)
s.button(320, 928, 32, 32, '+'); s.button(320, 964, 32, 32, '−')
# slider
s.text(16, 1232, 'Now', 12); s.text(360, 1232, '+3 days', 12, anchor='end')
s.line(16, 1248, 360, 1248); s.circle(48, 1248, 10, fill='#000')
scale_legend(s, 16, 1264, 344)
s.callout(352, 904, 7)

# links
s.rect(16, 1328, 344, 40, 8); s.text(32, 1353, 'Compare cities', 14); s.text(344, 1353, '›', 14, anchor='end')
s.callout(352, 1328, 8)
s.text(188, 1400, 'About this data · Sources', 12, '#666', 'middle')
s.callout(352, 1384, 9)
s.save('home-mobile.svg')

# ---------- 2. Home, desktop ----------
s = S(1280, 800, 'Home · desktop 1280×800 · populated state, Lahore selected')
s.rect(0, 0, 1280, 64)
s.circle(56, 32, 8, fill='#000'); s.text(72, 39, 'Smog Replay', 20, bold=True)
s.text(960, 38, 'Compare cities', 14); s.text(1096, 38, 'How accurate?', 14); s.text(1248, 38, 'About', 14, anchor='end')
s.callout(1256, 20, 1)

s.search(48, 88, 384, 'Lahore'); s.button(448, 88, 112, 48, '◎ Near me', rx=24)
s.callout(560, 80, 2)

s.rect(48, 160, 512, 192, 8)
s.text(72, 192, 'LAHORE · RIGHT NOW', 12, '#666')
s.swatch(72, 208, 72, 72, 4)
s.text(168, 240, 'Very unhealthy', 28, bold=True)
s.text(168, 264, 'Smog is thick across the city today.', 14, '#666')
s.text(72, 312, '210 µg/m³ PM2.5 · about 14× the WHO daily safe level', 14)
s.text(72, 336, 'Updated Sat 5 Dec, 8:00 am', 12, '#666')
s.callout(560, 160, 3)

s.rect(48, 368, 512, 88, 8)
s.text(72, 396, 'What to do today', 14, bold=True)
s.text(72, 420, '• Avoid outdoor exercise   • Wear an N95 mask outside', 14)
s.text(72, 440, '• Keep windows closed', 14)
s.callout(560, 368, 4)

s.text(48, 496, 'Next 3 days', 20, bold=True)
for i, (d, lvl, word) in enumerate([('Sun 6', 4, 'Very unhealthy'), ('Mon 7', 3, 'Unhealthy'), ('Tue 8', 3, 'Unhealthy')]):
    x = 48 + i * 176
    s.rect(x, 512, 160, 120, 8)
    s.text(x + 16, 540, d, 14, bold=True)
    s.swatch(x + 16, 552, 40, 40, lvl)
    s.text(x + 16, 616, word, 14)
s.text(48, 656, 'Forecasts can be off on the worst days. How accurate? ›', 12, '#666')
s.callout(560, 496, 5)
s.text(48, 701, 'Ask:', 14, bold=True)
s.chip(96, 680, 216, 'Which cities are worst now?')
s.chip(320, 680, 240, 'Was yesterday\'s forecast right?')
s.callout(560, 680, 6)

s.rect(600, 88, 632, 568, 8, fill='#e6e6e6')
s.text(916, 360, 'Map of Pakistan · colour = smog level', 14, '#666', 'middle')
s.text(916, 384, 'hover/tap a place to see its level', 12, '#666', 'middle')
s.circle(1000, 300, 7, fill='#000'); s.text(1012, 304, 'Lahore', 12)
s.button(1184, 104, 32, 32, '+'); s.button(1184, 144, 32, 32, '−')
s.rect(616, 600, 600, 40, 8)
s.text(632, 625, 'Now', 12); s.line(672, 620, 1128, 620); s.circle(696, 620, 10, fill='#000')
s.text(1200, 625, '+3 days', 12, anchor='end')
s.callout(1232, 80, 7)

scale_legend(s, 600, 672, 632)
s.callout(1232, 672, 8)
s.line(0, 744, 1280, 744)
s.text(48, 776, 'About this data · Sources · Data: PAQI / Hawanama', 12, '#666')
s.callout(400, 768, 9)
s.save('home-desktop.svg')

# ---------- 2b. Home, desktop, chat open ----------
s.p[0] = '<!-- Home · desktop 1280×800 · Ask panel open on the right, over the map -->'
s.rect(832, 64, 448, 680, fill='#fff')
s.text(856, 104, 'Ask about the air', 20, bold=True); s.text(1248, 104, '×', 20, anchor='end')
s.rect(856, 120, 216, 32, 16); s.text(872, 141, 'About: Lahore · now', 14); s.chevron(1048, 132)
s.callout(1256, 128, 10)
s.rect(1000, 176, 248, 40, 16); s.text(1016, 201, 'Which cities are worst now?', 14)
s.rect(856, 232, 368, 216, 8)
s.text(872, 260, 'Kasur is worst right now, then', 14)
s.text(872, 280, 'Sialkot and Lahore.', 14)
for i, (c, lvl, word, v) in enumerate([('Kasur', 5, 'Hazardous', 262), ('Sialkot', 4, 'Very unhealthy', 251), ('Lahore', 4, 'Very unhealthy', 210)]):
    y = 296 + i * 40
    s.swatch(872, y + 8, 24, 24, lvl); s.text(908, y + 25, c + ' · ' + word, 14); s.text(1208, y + 25, str(v), 14, anchor='end')
s.text(872, 436, 'Show on map ›', 12)
s.callout(1256, 232, 11)
s.text(856, 488, 'Ask next', 12, '#666')
s.chip(856, 504, 272, 'Which spots in Lahore are worst?')
s.chip(856, 544, 248, 'How many monitors are working?')
s.callout(1256, 504, 12)
s.rect(856, 656, 320, 48, 24); s.text(880, 685, 'Type a question…', 14, '#666')
s.circle(1208, 680, 20, fill='#000'); s.text(1208, 686, '↑', 14, '#fff', 'middle')
s.text(856, 728, 'Answers come from monitor readings and our forecasts.', 12, '#666')
s.callout(1256, 664, 13)
s.save('home-desktop-chat.svg')

# ---------- 2c. Ask, phone ----------
s = S(375, 812, 'Ask · mobile 375×812 · full-screen sheet opened from Home, one answered question')
s.rect(0, 0, 375, 56)
s.text(16, 36, 'Ask about the air', 20, bold=True); s.text(359, 36, '×', 20, anchor='end')
s.rect(16, 72, 216, 32, 16); s.text(32, 93, 'About: Lahore · now', 14); s.chevron(208, 84)
s.callout(352, 80, 1)
s.rect(104, 120, 256, 40, 16); s.text(120, 145, 'Which cities are worst now?', 14)
s.rect(16, 176, 320, 224, 8)
s.text(32, 204, 'Kasur is worst right now, then', 14)
s.text(32, 224, 'Sialkot and Lahore.', 14)
for i, (c, lvl, word, v) in enumerate([('Kasur', 5, 'Hazardous', 262), ('Sialkot', 4, 'Very unhealthy', 251), ('Lahore', 4, 'Very unhealthy', 210)]):
    y = 240 + i * 40
    s.swatch(32, y + 8, 24, 24, lvl); s.text(68, y + 25, c, 14, bold=True); s.text(132, y + 25, word, 12, '#666'); s.text(320, y + 25, str(v), 14, anchor='end')
s.text(32, 384, 'Show on map ›', 12)
s.callout(352, 184, 2)
s.text(16, 440, 'Ask next', 12, '#666')
s.chip(16, 456, 272, 'Which spots in Lahore are worst?')
s.chip(16, 496, 248, 'How many monitors are working?')
s.chip(16, 536, 248, 'Was yesterday\'s forecast right?')
s.callout(352, 456, 3)
s.line(0, 720, 375, 720)
s.rect(16, 736, 288, 48, 24); s.text(40, 765, 'Type a question…', 14, '#666')
s.circle(336, 760, 20, fill='#000'); s.text(336, 766, '↑', 14, '#fff', 'middle')
s.text(16, 804, 'Answers come from monitor readings and our forecasts.', 12, '#666')
s.callout(352, 704, 4)
s.save('chat-mobile.svg')

# ---------- 3. Compare places, phone ----------
s = S(375, 812, 'Compare cities · mobile 375×812 · populated state')
phone_header(s, back='Home')
s.text(16, 104, 'Compare cities', 28, bold=True)
s.text(16, 128, 'Smog level by city. Worst first.', 14, '#666')
s.callout(352, 84, 1)

s.rect(16, 144, 344, 40, 20)
s.rect(16, 144, 112, 40, 20, fill='#000')
s.text(72, 169, 'Now', 14, '#fff', 'middle'); s.text(188, 169, 'Tomorrow', 14, anchor='middle'); s.text(304, 169, 'Day after', 14, anchor='middle')
s.callout(352, 140, 2)

s.search(16, 200, 344, 'Find a city')
s.callout(352, 196, 3)

rows = [('Kasur', 5, 'Hazardous', 262), ('Sialkot', 4, 'Very unhealthy', 251), ('Lahore', 4, 'Very unhealthy', 210),
        ('Faisalabad', 4, 'Very unhealthy', 198), ('Multan', 3, 'Unhealthy', 140), ('Islamabad', 3, 'Unhealthy', 96),
        ('Karachi', 2, 'Moderate', 48), ('Quetta', 2, 'Moderate', 38)]
for i, (c, lvl, word, v) in enumerate(rows):
    y = 264 + i * 56
    s.line(16, y + 56, 360, y + 56)
    s.swatch(16, y + 12, 32, 32, lvl)
    s.text(64, y + 26, c, 14, bold=True)
    s.text(64, y + 44, word, 12, '#666')
    s.text(320, y + 34, f'{v}', 14, anchor='end')
s.text(320, 256, 'µg/m³', 12, '#666', 'end')
s.callout(352, 280, 4)
s.button(16, 720, 344, 40, 'Show all 60 cities')
s.text(188, 792, 'Only cities with a working monitor are listed.', 12, '#666', 'middle')
s.callout(352, 784, 5)
s.save('compare-mobile.svg')

# ---------- 4. How accurate, phone ----------
s = S(375, 812, 'How accurate is this? · mobile 375×812 · populated state')
phone_header(s, back='Home')
s.text(16, 104, 'How accurate is this?', 28, bold=True)
s.text(16, 128, 'We check every forecast against what', 14, '#666')
s.text(16, 148, 'monitors later measured.', 14, '#666')
s.callout(352, 84, 1)

s.rect(16, 168, 200, 40, 4); s.text(32, 193, 'Lahore', 14); s.chevron(192, 184)
s.callout(232, 188, 2)

s.rect(16, 224, 344, 136, 8)
s.text(32, 256, 'Last 4 weeks, 1 day ahead', 12, '#666')
s.text(32, 288, 'Got the level right', 20, bold=True)
s.text(32, 312, '7 days out of 10', 20, bold=True)
s.text(32, 344, 'Usually too low on the very worst days.', 14, '#666')
s.callout(352, 224, 3)

s.text(16, 400, 'Forecast vs measured', 20, bold=True)
s.rect(16, 416, 344, 200, 8, fill='#e6e6e6')
s.p.append('<polyline points="32,560 80,520 128,540 176,480 224,500 272,450 320,470 344,440" fill="none"/>')
s.p.append('<polyline points="32,550 80,500 128,530 176,440 224,470 272,420 320,445 344,425" fill="none" stroke-dasharray="6 4"/>')
s.line(32, 640, 56, 640); s.text(64, 644, 'Forecast', 12)
s.line(144, 640, 168, 640, dash=True); s.text(176, 644, 'Measured', 12)
s.text(16, 672, 'Daily average, last 30 days', 12, '#666')
s.callout(352, 400, 4)

s.line(16, 696, 360, 696)
s.text(16, 728, 'Explore the details (for experts)', 14); s.text(360, 728, '›', 14, anchor='end')
s.text(16, 748, 'Error tables, model comparisons, downloads', 12, '#666')
s.callout(352, 716, 5)
s.save('accuracy-mobile.svg')

# ---------- 5. Flow ----------
s = S(1280, 640, 'Site map · 3 pages for everyone, Ask panel from any page, 1 expert area behind a link')
boxes = [(48, 'Home', ['City search', 'Level right now', 'What to do', 'Next 3 days', 'Map + time slider']),
         (368, 'Compare cities', ['Ranked list', 'Now / Tomorrow', 'Find a city']),
         (688, 'How accurate is this?', ['One plain sentence', 'Forecast vs measured', '“Details” link']),
         (1008, 'Expert details', ['Existing Benchmark,', 'Districts, Station', 'forecasts & replays'])]
for x, t, items in boxes:
    dashed = t == 'Expert details'
    s.rect(x, 96, 224, 264, 8, dash=dashed)
    s.text(x + 16, 128, t, 20, bold=True)
    s.line(x, 144, x + 224, 144, dash=dashed)
    for j, it in enumerate(items):
        s.text(x + 16, 176 + j * 28, it, 14, '#000' if not dashed else '#666')
s.text(48, 56, 'Everyone sees', 14, '#666'); s.text(1008, 56, 'Behind one link', 14, '#666')
for x1, x2 in [(272, 368), (592, 688), (912, 1008)]:
    s.line(x1, 228, x2 - 8, 228)
    s.p.append(f'<polygon points="{x2-8},222 {x2},228 {x2-8},234" fill="#000"/>')
s.text(320, 216, 'menu', 12, '#666', 'middle'); s.text(640, 216, 'menu', 12, '#666', 'middle'); s.text(960, 216, 'link', 12, '#666', 'middle')
s.p.append('<path d="M224 360 C 224 432, 800 432, 800 368" fill="none" stroke-dasharray="6 4"/>')
s.text(512, 448, '“How accurate?” link under the 3-day forecast', 12, '#666', 'middle')
s.rect(48, 488, 544, 120, 8)
s.text(64, 520, 'Ask about the air  (panel, opens over any page)', 20, bold=True)
s.text(64, 552, 'Tap-a-question chips first, typing second', 14)
s.text(64, 576, 'Answers about the place and time you are looking at', 14)
s.line(120, 360, 120, 480); s.p.append('<polygon points="114,480 120,488 126,480" fill="#000"/>')
s.text(128, 432, 'Ask card', 12, '#666')
s.save('flow.svg')
print('ok')
