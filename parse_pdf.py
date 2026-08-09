import pymupdf
import html
import re

def rgb_to_hex(color_int):
    if color_int == 0:
        return None
    r = (color_int >> 16) & 255
    g = (color_int >> 8) & 255
    b = color_int & 255
    return f"#{r:02x}{g:02x}{b:02x}"

def format_span(span):
    text = html.escape(span['text'])
    flags = span['flags']
    color = span['color']

    is_bold = bool(flags & 16) or 'Bold' in span['font']
    is_italic = bool(flags & 2) or 'Italic' in span['font']
    is_sup = bool(flags & 1) or span['size'] < 10

    if is_bold:
        text = f"<strong>{text}</strong>"
    if is_italic:
        text = f"<em>{text}</em>"
    if is_sup:
        text = f"<sup>{text}</sup>"

    hex_color = rgb_to_hex(color)
    if hex_color:
        text = f'<span style="color: {hex_color};">{text}</span>'

    return text

def build_html_from_spans(spans_list):
    # Groups spans into paragraphs based on 'new_block' and 'new_line'
    html_out = ""
    in_p = False

    for span in spans_list:
        if span.get('new_block') or span.get('new_line'):
            if in_p:
                html_out += "</p>\n"
            html_out += "<p>"
            in_p = True

        if not in_p:
            html_out += "<p>"
            in_p = True

        html_out += format_span(span)

    if in_p:
        html_out += "</p>"

    return html_out

def parse_pdf():
    doc = pymupdf.open("test_convert_moodle.pdf")

    spans = []
    for page in doc:
        page_dict = page.get_text("dict")
        for block in page_dict["blocks"]:
            if block["type"] == 0:
                first_in_block = True
                for line in block["lines"]:
                    first_in_line = True
                    for span in line["spans"]:
                        span['new_block'] = first_in_block
                        span['new_line'] = first_in_line and not first_in_block # Don't mark new_line if it's already new_block
                        first_in_block = False
                        first_in_line = False
                        spans.append(span)

    questions = []
    current_question = None
    current_option = None

    def is_question_number(span_index):
        span = spans[span_index]
        text = span['text']

        m = re.match(r'^(\d+)\s(.*)', text)
        if m:
            return m.group(1), m.group(2)
        m = re.match(r'^(\d+)\s*$', text)
        if m:
            if span['size'] > 10 and not (span['flags'] & 1):
                if span_index == 0 or span['new_block']:
                    return m.group(1), ""
                prev_text = spans[span_index-1]['text'].strip() if span_index > 0 else ""
                if prev_text in ["No", "Teks", ""]:
                    return m.group(1), ""

        return None, text

    state = "START"
    i = 0
    while i < len(spans):
        span = spans[i]
        text = span['text']

        if text.strip() in ["No", "Teks"]:
            i += 1
            continue

        q_num, rem_text = is_question_number(i)

        if q_num and int(q_num) > 0 and not "Jawaban:" in text:
            if current_question:
                if current_option:
                    current_question["options"].append(current_option)
                questions.append(current_question)

            current_question = {
                "number": q_num,
                "text_spans": [],
                "options": [],
                "answer": None
            }
            current_option = None
            state = "QUESTION"

            if rem_text:
                span_copy = dict(span)
                span_copy['text'] = rem_text
                # Since we stripped the question number, if this was the start of a block, rem_text is now the start.
                span_copy['new_block'] = span['new_block']
                span_copy['new_line'] = span['new_line']
                current_question["text_spans"].append(span_copy)
            i += 1
            continue

        if state == "QUESTION" or state == "OPTIONS":
            if "Jawaban:" in text:
                full_j = text
                j = i + 1
                while j < len(spans) and j < i + 5 and not spans[j]['new_block'] and not spans[j]['new_line']:
                    full_j += spans[j]['text']
                    j += 1

                ans_match = re.search(r'Jawaban:\s*([a-z])\.', full_j)
                if ans_match:
                    current_question["answer"] = ans_match.group(1)

                i = j
                continue

            opt_match = None
            if span['new_block'] or span['new_line'] or text.strip().startswith('a.') or text.strip().startswith('b.') or text.strip().startswith('c.'):
                opt_match = re.match(r'^\s*([a-z])\.\s*(.*)', text)

            if opt_match and not "Jawaban:" in text:
                if current_option:
                    current_question["options"].append(current_option)

                opt_letter = opt_match.group(1)
                rem_text = opt_match.group(2)

                current_option = {
                    "letter": opt_letter,
                    "text_spans": []
                }
                state = "OPTIONS"
                if rem_text:
                    span_copy = dict(span)
                    span_copy['text'] = rem_text
                    span_copy['new_block'] = True # Always start options on a new block conceptually
                    span_copy['new_line'] = False
                    current_option["text_spans"].append(span_copy)
                i += 1
                continue

            if span['font'] == 'ArialMT' and text.strip() == '':
                i += 1
                continue

            if state == "QUESTION":
                current_question["text_spans"].append(span)
            elif state == "OPTIONS":
                current_option["text_spans"].append(span)

        i += 1

    if current_question:
        if current_option:
            current_question["options"].append(current_option)
        questions.append(current_question)

    return questions

def escape_xml(s):
    # Escape minimal XML characters, but we only really need it for standard text, not CDATA
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace("\"", "&quot;").replace("'", "&apos;")

def build_xml_string(questions):
    xml = []
    xml.append('<?xml version="1.0" encoding="UTF-8"?>')
    xml.append('<quiz>')

    xml.append('  <question type="category">')
    xml.append('    <category>')
    xml.append('      <text>$module$/top/Default for Test1</text>')
    xml.append('    </category>')
    xml.append('    <info format="moodle_auto_format">')
    xml.append('      <text>The default category for questions shared in context \'Test1\'.</text>')
    xml.append('    </info>')
    xml.append('    <idnumber/>')
    xml.append('  </question>')

    for q in questions:
        xml.append('  <question type="multichoice">')

        xml.append('    <name>')
        xml.append(f'      <text>Test soal {escape_xml(q["number"])}</text>')
        xml.append('    </name>')

        xml.append('    <questiontext format="html">')
        q_html = build_html_from_spans(q['text_spans'])
        xml.append(f'      <text><![CDATA[{q_html}]]></text>')
        xml.append('    </questiontext>')

        xml.append('    <generalfeedback format="html"><text/></generalfeedback>')
        xml.append('    <defaultgrade>0.2000000</defaultgrade>')
        xml.append('    <penalty>0.3333333</penalty>')
        xml.append('    <hidden>0</hidden>')
        xml.append('    <idnumber/>')
        xml.append('    <single>true</single>')
        xml.append('    <shuffleanswers>true</shuffleanswers>')
        xml.append('    <answernumbering>ABCD</answernumbering>')
        xml.append('    <showstandardinstruction>0</showstandardinstruction>')

        xml.append('    <correctfeedback format="html"><text><![CDATA[<p>Your answer is correct.</p>]]></text></correctfeedback>')
        xml.append('    <partiallycorrectfeedback format="html"><text><![CDATA[<p>Your answer is partially correct.</p>]]></text></partiallycorrectfeedback>')
        xml.append('    <incorrectfeedback format="html"><text><![CDATA[<p>Your answer is incorrect.</p>]]></text></incorrectfeedback>')
        xml.append('    <shownumcorrect/>')

        for opt in q['options']:
            fraction = "100" if q['answer'] and opt['letter'] == q['answer'] else "-5"
            xml.append(f'    <answer fraction="{fraction}" format="html">')
            opt_html = build_html_from_spans(opt['text_spans'])
            xml.append(f'      <text><![CDATA[{opt_html}]]></text>')
            xml.append('      <feedback format="html"><text/></feedback>')
            xml.append('    </answer>')

        xml.append('  </question>')

    xml.append('</quiz>')
    return "\n".join(xml)

if __name__ == "__main__":
    questions = parse_pdf()
    xml_str = build_xml_string(questions)
    with open("test_convert_moodle.xml", "w", encoding="utf-8") as f:
        f.write(xml_str + "\n")
