import re, sys

sys.stdout.reconfigure(encoding='utf-8')
svg = open('output_font/font.svg', encoding='utf-8').read()

idx = svg.find('uniB83')
if idx < 0:
    idx = svg.find('unib83')

if idx > 0:
    # Extract path d= value
    snippet = svg[idx:idx+600]
    d_match = re.search(r'd="([^"]*)"', snippet)
    if d_match:
        d = d_match.group(1)
        print(f"Path length: {len(d)} chars")
        print(f"Path data: {d[:300]}")
        # Count M commands = number of contours
        m_count = d.count('M')
        print(f"Number of sub-paths (M commands): {m_count}")
    else:
        print("No path data found!")
else:
    print("Aytham glyph not found in font.svg!")
