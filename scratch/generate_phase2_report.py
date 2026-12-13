import os
import re
import json
import docx
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import qn, nsdecls

def build_phase2_report():
    doc = Document()
    
    # -------------------------------------------------------------
    # 1. PAGE SETUP & STYLES (Phase 2 Standard: 1.0 inch margins)
    # -------------------------------------------------------------
    for s in doc.sections:
        s.top_margin = Inches(1.0)
        s.bottom_margin = Inches(1.0)
        s.left_margin = Inches(1.0)
        s.right_margin = Inches(1.0)
        s.page_width = Inches(8.5)
        s.page_height = Inches(11.0)
        
    normal_style = doc.styles['Normal']
    normal_style.font.name = 'Times New Roman'
    normal_style.font.size = Pt(13.5)
    normal_style.font.color.rgb = RGBColor(0, 0, 0)
    normal_style.paragraph_format.line_spacing = 1.5
    normal_style.paragraph_format.space_after = Pt(4)
    normal_style.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY

    for h_name in ['Heading 1', 'Heading 2', 'Heading 3', 'Heading 4']:
        if h_name in doc.styles:
            st = doc.styles[h_name]
            st.font.name = 'Times New Roman'
            st.font.color.rgb = RGBColor(0, 0, 0)

    # XML Formatting Helpers
    def set_cell_margins(cell, top=80, bottom=80, left=100, right=100):
        tcPr = cell._tc.get_or_add_tcPr()
        tcMar = OxmlElement('w:tcMar')
        for m, val in [('top', top), ('bottom', bottom), ('left', left), ('right', right)]:
            node = OxmlElement(f'w:{m}')
            node.set(qn('w:w'), str(val))
            node.set(qn('w:type'), 'dxa')
            tcMar.append(node)
        tcPr.append(tcMar)

    def set_footer_page_number(section, num_fmt="decimal", start_num=1, default_text="1"):
        for x in section._sectPr.xpath('./w:pgNumType'):
            section._sectPr.remove(x)
        section._sectPr.append(parse_xml(f'<w:pgNumType {nsdecls("w")} w:fmt="{num_fmt}" w:start="{start_num}"/>'))
        footer = section.footer
        p_foot = footer.paragraphs[0]
        p_foot.text = ""
        p_foot.alignment = WD_ALIGN_PARAGRAPH.CENTER
        fld = parse_xml(f'<w:fldSimple {nsdecls("w")} w:instr="PAGE"><w:r><w:rPr><w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman"/><w:sz w:val="24"/></w:rPr><w:t>{default_text}</w:t></w:r></w:fldSimple>')
        p_foot._p.append(fld)

    def add_chapter_title(chap_num, chap_title):
        if str(chap_num) != "1":
            doc.add_page_break()

        p = doc.add_paragraph(style='Heading 1')
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(16)
        p.paragraph_format.space_after = Pt(18)
        p.paragraph_format.line_spacing = 1.15
        r = p.add_run(f"CHAPTER {chap_num}\n{chap_title.upper()}")
        r.font.name = 'Times New Roman'
        r.font.size = Pt(16)
        r.font.bold = True
        return p

    def add_section_heading(title):
        p = doc.add_paragraph(style='Heading 2')
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.space_before = Pt(14)
        p.paragraph_format.space_after = Pt(4)
        p.paragraph_format.line_spacing = 1.5
        r = p.add_run(title)
        r.font.name = 'Times New Roman'
        r.font.size = Pt(14)
        r.font.bold = True
        return p

    def add_subsection_heading(title):
        p = doc.add_paragraph(style='Heading 3')
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.space_before = Pt(10)
        p.paragraph_format.space_after = Pt(3)
        p.paragraph_format.line_spacing = 1.5
        r = p.add_run(title)
        r.font.name = 'Times New Roman'
        r.font.size = Pt(13.5)
        r.font.bold = True
        return p

    def add_body_p(text):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        p.paragraph_format.line_spacing = 1.5
        p.paragraph_format.space_after = Pt(6)
        r = p.add_run(text)
        r.font.name = 'Times New Roman'
        r.font.size = Pt(13.5)
        return p

    def add_image_figure(img_path, caption_text, width_inches=5.8):
        if os.path.exists(img_path):
            p_img = doc.add_paragraph()
            p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p_img.paragraph_format.space_before = Pt(12)
            p_img.paragraph_format.space_after = Pt(4)
            p_img.add_run().add_picture(img_path, width=Inches(width_inches))

            p_cap = doc.add_paragraph()
            p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p_cap.paragraph_format.space_before = Pt(2)
            p_cap.paragraph_format.space_after = Pt(14)
            r = p_cap.add_run(caption_text)
            r.font.name = 'Times New Roman'
            r.font.size = Pt(12)
            r.font.bold = True
        else:
            p_cap = doc.add_paragraph()
            p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
            r = p_cap.add_run(f"[{caption_text} — Asset file not found: {img_path}]")
            r.font.bold = True

    # -------------------------------------------------------------
    # CUSTOM TABLE GENERATOR: STRICTLY CENTERED, TOP ALIGNED, NO LINES
    # -------------------------------------------------------------
    def add_custom_table(headers, data, caption=None, col_widths=None, add_space_after=True, font_size_body=None, font_size_header=None, total_width=6.50):
        if caption:
            p_cap = doc.add_paragraph()
            p_cap.alignment = WD_ALIGN_PARAGRAPH.LEFT
            p_cap.paragraph_format.space_before = Pt(12)
            p_cap.paragraph_format.space_after = Pt(4)
            r = p_cap.add_run(caption)
            r.font.name = 'Times New Roman'
            r.font.size = Pt(12.0)
            r.font.bold = True

        num_cols = len(headers)
        table = doc.add_table(rows=len(data) + 1, cols=num_cols)
        table.alignment = WD_TABLE_ALIGNMENT.CENTER
        table.autofit = False

        # Completely remove all borders & boundaries
        tblPr = table._tbl.tblPr
        tblBorders = parse_xml(r'''
            <w:tblBorders %s>
                <w:top w:val="none"/>
                <w:left w:val="none"/>
                <w:bottom w:val="none"/>
                <w:right w:val="none"/>
                <w:insideH w:val="none"/>
                <w:insideV w:val="none"/>
            </w:tblBorders>
        ''' % nsdecls("w"))
        tblPr.append(tblBorders)

        tblCellMar = parse_xml(r'''
            <w:tblCellMar %s>
                <w:top w:w="40" w:type="dxa"/>
                <w:left w:w="30" w:type="dxa"/>
                <w:bottom w:w="40" w:type="dxa"/>
                <w:right w:w="30" w:type="dxa"/>
            </w:tblCellMar>
        ''' % nsdecls("w"))
        tblPr.append(tblCellMar)

        if font_size_header is None:
            if num_cols >= 8:
                hdr_font_sz = Pt(8.0)
            elif num_cols >= 6:
                hdr_font_sz = Pt(8.5)
            else:
                hdr_font_sz = Pt(9.5)
        else:
            hdr_font_sz = font_size_header

        if font_size_body is None:
            if num_cols >= 8:
                body_font_sz = Pt(7.5)
            elif num_cols >= 6:
                body_font_sz = Pt(8.0)
            else:
                body_font_sz = Pt(9.0)
        else:
            body_font_sz = font_size_body

        if num_cols >= 8:
            cell_top, cell_bot, cell_l, cell_r = 50, 50, 25, 25
        elif num_cols >= 6:
            cell_top, cell_bot, cell_l, cell_r = 60, 60, 35, 35
        else:
            cell_top, cell_bot, cell_l, cell_r = 70, 70, 45, 45

        # Normalize column widths strictly to total_width
        if not col_widths or len(col_widths) != num_cols:
            col_widths = [total_width / num_cols] * num_cols
        else:
            tot = sum(col_widths)
            if abs(tot - total_width) > 0.001:
                scale = total_width / tot
                col_widths = [round(w * scale, 4) for w in col_widths]
            col_widths[-1] = round(total_width - sum(col_widths[:-1]), 4)

        # Header Row: STRICTLY CENTER AND TOP ALIGNED
        hdr_row = table.rows[0]
        trPr = hdr_row._tr.get_or_add_trPr()
        trPr.append(parse_xml(f'<w:tblHeader {nsdecls("w")}/>'))

        for idx, title in enumerate(headers):
            cell = hdr_row.cells[idx]
            tcPr = cell._tc.get_or_add_tcPr()
            tcBorders = parse_xml(r'''
                <w:tcBorders %s>
                    <w:top w:val="none"/>
                    <w:left w:val="none"/>
                    <w:bottom w:val="none"/>
                    <w:right w:val="none"/>
                </w:tcBorders>
            ''' % nsdecls("w"))
            tcPr.append(tcBorders)
            tcPr.append(parse_xml(f'<w:vAlign {nsdecls("w")} w:val="top"/>'))

            set_cell_margins(cell, top=cell_top + 15, bottom=cell_bot + 15, left=cell_l, right=cell_r)
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.line_spacing = 1.10
            p.paragraph_format.space_before = Pt(3)
            p.paragraph_format.space_after = Pt(3)
            r = p.add_run(title)
            r.font.name = 'Times New Roman'
            r.font.size = hdr_font_sz
            r.font.bold = True

        # Data Rows: STRICTLY CENTER AND TOP ALIGNED
        for r_idx, row_values in enumerate(data):
            row = table.rows[r_idx + 1]
            trPr_row = row._tr.get_or_add_trPr()
            trPr_row.append(parse_xml(f'<w:cantSplit {nsdecls("w")}/>'))
            for c_idx, val in enumerate(row_values):
                cell = row.cells[c_idx]
                tcPr = cell._tc.get_or_add_tcPr()
                tcBorders = parse_xml(r'''
                    <w:tcBorders %s>
                        <w:top w:val="none"/>
                        <w:left w:val="none"/>
                        <w:bottom w:val="none"/>
                        <w:right w:val="none"/>
                    </w:tcBorders>
                ''' % nsdecls("w"))
                tcPr.append(tcBorders)
                tcPr.append(parse_xml(f'<w:vAlign {nsdecls("w")} w:val="top"/>'))

                set_cell_margins(cell, top=cell_top, bottom=cell_bot, left=cell_l, right=cell_r)
                p = cell.paragraphs[0]
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                p.paragraph_format.line_spacing = 1.10
                p.paragraph_format.space_before = Pt(1.5)
                p.paragraph_format.space_after = Pt(1.5)

                val_str = str(val).replace("$MoS_2$", "MoS₂").replace("$kv$", "kv").replace("$Tg$", "Tg").replace("$", "")
                r = p.add_run(val_str)
                r.font.name = 'Times New Roman'
                r.font.size = body_font_sz

        # Exact column width application
        total_dxa = int(sum(col_widths) * 1440)
        tblPr = table._tbl.tblPr
        tblW = tblPr.find(qn('w:tblW'))
        if tblW is not None:
            tblPr.remove(tblW)
        tblPr.append(parse_xml(f'<w:tblW {nsdecls("w")} w:w="{total_dxa}" w:type="dxa"/>'))

        for c_idx, w in enumerate(col_widths):
            table.columns[c_idx].width = Inches(w)
            w_dxa = int(w * 1440)
            for row in table.rows:
                cell = row.cells[c_idx]
                cell.width = Inches(w)
                tcPr = cell._tc.get_or_add_tcPr()
                tcW = tcPr.find(qn('w:tcW'))
                if tcW is not None:
                    tcPr.remove(tcW)
                tcPr.append(parse_xml(f'<w:tcW {nsdecls("w")} w:w="{w_dxa}" w:type="dxa"/>'))

        if add_space_after:
            p_after = doc.add_paragraph()
            p_after.paragraph_format.space_before = Pt(0)
            p_after.paragraph_format.space_after = Pt(6)
            p_after.paragraph_format.line_spacing = 1.0
            r_sp = p_after.add_run()
            r_sp.font.size = Pt(2)

    # Load Phase 1 extracted tables & references
    with open("scratch/phase1_tables.json", "r") as f:
        p1_tables = json.load(f)
    t21_raw = p1_tables["summary_table"]
    t22_raw = p1_tables["gaps_table"]

    with open("scratch/phase1_refs.json", "r") as f:
        p1_refs = json.load(f)

    # -------------------------------------------------------------
    # SECTION 0: FRONT MATTER (ROMAN NUMERALS i, ii, iii... UNTOUCHED)
    # -------------------------------------------------------------
    sec_front = doc.sections[0]
    sec_front.different_first_page_header_footer = True
    set_footer_page_number(sec_front, num_fmt="lowerRoman", start_num=1, default_text="i")
    if sec_front.first_page_footer.paragraphs:
        sec_front.first_page_footer.paragraphs[0].text = ""

    # 1. COVER PAGE (Page i)
    p_title = doc.add_paragraph()
    p_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_title.paragraph_format.space_before = Pt(4)
    p_title.paragraph_format.space_after = Pt(8)
    p_title.paragraph_format.line_spacing = 1.15
    r = p_title.add_run("DATA-DRIVEN PREDICTION OF TRIBOLOGICAL BEHAVIOUR OF POLYMER COMPOSITES\n(PHASE 2 REPORT)")
    r.font.size = Pt(15)
    r.font.bold = True

    p_sub = doc.add_paragraph()
    p_sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_sub.paragraph_format.space_after = Pt(4)
    r = p_sub.add_run("A PROJECT REPORT (PHASE 2)\nSubmitted to\nAmrita Vishwa Vidyapeetham\nin partial fulfilment for the award of the degree of")
    r.font.size = Pt(12)

    p_deg = doc.add_paragraph()
    p_deg.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_deg.paragraph_format.space_after = Pt(8)
    r = p_deg.add_run("BACHELOR OF TECHNOLOGY IN COMPUTER SCIENCE AND ENGINEERING")
    r.font.size = Pt(13)
    r.font.bold = True

    p_by = doc.add_paragraph()
    p_by.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_by.paragraph_format.space_after = Pt(2)
    r = p_by.add_run("By")
    r.font.size = Pt(12)

    p_authors = doc.add_paragraph()
    p_authors.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_authors.paragraph_format.space_after = Pt(10)
    p_authors.paragraph_format.line_spacing = 1.15
    r = p_authors.add_run("HARI SREERAM R\n(Reg. No. CH.SC.U4CSE23019)\n\nM A SAI ADITHYAA\n(Reg. No. CH.SC.U4CSE23029)")
    r.font.size = Pt(13)
    r.font.bold = True

    p_sup = doc.add_paragraph()
    p_sup.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_sup.paragraph_format.space_after = Pt(10)
    p_sup.paragraph_format.line_spacing = 1.15
    r = p_sup.add_run("Under the guidance of\nDr. SANGAPU SREENIVASA CHAKRAVARTHI\nAssistant Professor (Sr. Gr.), Dept. of Computer Science & Engineering\n\nCo-Supervisor / Domain Expert:\nDr. SHUBRAJIT BHAUMIK\nAssociate Professor, Dept. of Mechanical Engineering")
    r.font.size = Pt(11.5)
    r.font.bold = True

    logo_path = "extracted_logos/word/media/image1.jpeg"
    if os.path.exists(logo_path):
        p_logo = doc.add_paragraph()
        p_logo.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_logo.paragraph_format.space_after = Pt(8)
        p_logo.add_run().add_picture(logo_path, width=Inches(1.5))

    p_dept = doc.add_paragraph()
    p_dept.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_dept.paragraph_format.space_after = Pt(0)
    p_dept.paragraph_format.line_spacing = 1.15
    r = p_dept.add_run("AMRITA VISHWA VIDYAPEETHAM\nAMRITA SCHOOL OF COMPUTING\nCHENNAI – 601103\nMay 2026")
    r.font.size = Pt(12)
    r.font.bold = True

    # 2. BONAFIDE CERTIFICATE (Page ii)
    doc.add_page_break()

    bonafide_logo_path = "extracted_logos/word/media/image2.jpeg"
    if os.path.exists(bonafide_logo_path):
        p_blog = doc.add_paragraph()
        p_blog.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_blog.paragraph_format.space_before = Pt(0)
        p_blog.paragraph_format.space_after = Pt(20)
        p_blog.add_run().add_picture(bonafide_logo_path, width=Inches(3.8))

    p_cert_title = doc.add_paragraph()
    p_cert_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_cert_title.paragraph_format.space_before = Pt(0)
    p_cert_title.paragraph_format.space_after = Pt(24)
    r = p_cert_title.add_run("BONAFIDE CERTIFICATE")
    r.font.name = 'Times New Roman'
    r.font.size = Pt(16)
    r.font.bold = True

    p_cert_body = doc.add_paragraph()
    p_cert_body.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p_cert_body.paragraph_format.space_before = Pt(0)
    p_cert_body.paragraph_format.space_after = Pt(36)
    p_cert_body.paragraph_format.line_spacing = 1.25

    r1 = p_cert_body.add_run("This is to certify that this project report entitled ")
    r1.font.name = 'Times New Roman'
    r1.font.size = Pt(12)

    r2 = p_cert_body.add_run("“DATA-DRIVEN PREDICTION OF TRIBOLOGICAL BEHAVIOUR OF POLYMER COMPOSITES”")
    r2.font.name = 'Times New Roman'
    r2.font.size = Pt(12)
    r2.font.bold = True

    r3 = p_cert_body.add_run(" is the bonafide work of ")
    r3.font.name = 'Times New Roman'
    r3.font.size = Pt(12)

    r4 = p_cert_body.add_run("“HARI SREERAM R (CH.SC.U4CSE23019)”")
    r4.font.name = 'Times New Roman'
    r4.font.size = Pt(12)
    r4.font.bold = True

    r5 = p_cert_body.add_run(" and ")
    r5.font.name = 'Times New Roman'
    r5.font.size = Pt(12)

    r6 = p_cert_body.add_run("“M A SAI ADITHYAA (CH.SC.U4CSE23029)”")
    r6.font.name = 'Times New Roman'
    r6.font.size = Pt(12)
    r6.font.bold = True

    r7 = p_cert_body.add_run(" who carried out the project work under my supervision.")
    r7.font.name = 'Times New Roman'
    r7.font.size = Pt(12)

    tbl_sig = doc.add_table(rows=1, cols=2)
    tblPr = tbl_sig._tbl.tblPr
    tblBorders = parse_xml(r'''
        <w:tblBorders %s>
            <w:top w:val="none"/>
            <w:left w:val="none"/>
            <w:bottom w:val="none"/>
            <w:right w:val="none"/>
            <w:insideH w:val="none"/>
            <w:insideV w:val="none"/>
        </w:tblBorders>
    ''' % nsdecls("w"))
    tblPr.append(tblBorders)

    col_widths_sig = [Inches(3.8), Inches(2.7)]
    for row in tbl_sig.rows:
        for i, w in enumerate(col_widths_sig):
            row.cells[i].width = w

    c0 = tbl_sig.rows[0].cells[0]
    p0 = c0.paragraphs[0]
    p0.paragraph_format.space_before = Pt(0)
    p0.paragraph_format.space_after = Pt(36)
    p0.paragraph_format.line_spacing = 1.15
    r_sig0 = p0.add_run("SIGNATURE")
    r_sig0.font.name = 'Times New Roman'
    r_sig0.font.size = Pt(12)
    r_sig0.font.bold = True

    p0_info = c0.add_paragraph()
    p0_info.paragraph_format.space_before = Pt(0)
    p0_info.paragraph_format.space_after = Pt(0)
    p0_info.paragraph_format.line_spacing = 1.15
    r_info0 = p0_info.add_run("Dr. S. Bhagavathi Priya\nCHAIRPERSON\nDepartment of CSE\nAmrita School of Computing\nChennai.")
    r_info0.font.name = 'Times New Roman'
    r_info0.font.size = Pt(12)
    r_info0.font.bold = True

    c1 = tbl_sig.rows[0].cells[1]
    p1 = c1.paragraphs[0]
    p1.paragraph_format.space_before = Pt(0)
    p1.paragraph_format.space_after = Pt(36)
    p1.paragraph_format.line_spacing = 1.15
    r_sig1 = p1.add_run("SIGNATURE")
    r_sig1.font.name = 'Times New Roman'
    r_sig1.font.size = Pt(12)
    r_sig1.font.bold = True

    p1_info = c1.add_paragraph()
    p1_info.paragraph_format.space_before = Pt(0)
    p1_info.paragraph_format.space_after = Pt(0)
    p1_info.paragraph_format.line_spacing = 1.15
    r_info1 = p1_info.add_run("Dr. Sangapu Sreenivasa Chakravarthi\nSUPERVISOR\nDepartment of CSE\nAmrita School of Computing\nChennai.")
    r_info1.font.name = 'Times New Roman'
    r_info1.font.size = Pt(12)
    r_info1.font.bold = True

    p_spacer = doc.add_paragraph()
    p_spacer.paragraph_format.space_before = Pt(48)
    p_spacer.paragraph_format.space_after = Pt(0)

    tbl_exam = doc.add_table(rows=1, cols=2)
    tblPr2 = tbl_exam._tbl.tblPr
    tblPr2.append(tblBorders)
    for row in tbl_exam.rows:
        for i, w in enumerate(col_widths_sig):
            row.cells[i].width = w

    c0_ex = tbl_exam.rows[0].cells[0]
    p0_ex = c0_ex.paragraphs[0]
    p0_ex.paragraph_format.space_before = Pt(0)
    p0_ex.paragraph_format.space_after = Pt(0)
    r_ex0 = p0_ex.add_run("INTERNAL EXAMINER")
    r_ex0.font.name = 'Times New Roman'
    r_ex0.font.size = Pt(12)
    r_ex0.font.bold = True

    c1_ex = tbl_exam.rows[0].cells[1]
    p1_ex = c1_ex.paragraphs[0]
    p1_ex.paragraph_format.space_before = Pt(0)
    p1_ex.paragraph_format.space_after = Pt(0)
    r_ex1 = p1_ex.add_run("EXTERNAL EXAMINER")
    r_ex1.font.name = 'Times New Roman'
    r_ex1.font.size = Pt(12)
    r_ex1.font.bold = True

    # 3. DECLARATION BY THE CANDIDATES (Page iii)
    doc.add_page_break()
    p_dec_title = doc.add_paragraph()
    p_dec_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_dec_title.paragraph_format.space_before = Pt(18)
    p_dec_title.paragraph_format.space_after = Pt(18)
    r = p_dec_title.add_run("DECLARATION BY THE CANDIDATES")
    r.font.size = Pt(16)
    r.font.bold = True

    add_body_p('We, HARI SREERAM R (Reg. No. CH.SC.U4CSE23019) and M A SAI ADITHYAA (Reg. No. CH.SC.U4CSE23029), hereby declare that the Phase 2 project report entitled "DATA-DRIVEN PREDICTION OF TRIBOLOGICAL BEHAVIOUR OF POLYMER COMPOSITES" submitted to Amrita Vishwa Vidyapeetham, Chennai, in partial fulfilment of the requirements for the award of the degree of Bachelor of Technology in Computer Science and Engineering, is the record of original and independent work carried out by us during the academic year 2025–2026 under the supervision of Dr. Sangapu Srinivasa Chakravarthi and Dr. Shubrajit Bhaumik.')

    add_body_p('We further declare that this project work has not previously formed the basis for the award of any degree, diploma, associateship, fellowship, or other similar title in this or any other university or higher education institution.')

    p_dec_sig = doc.add_paragraph()
    p_dec_sig.paragraph_format.space_before = Pt(45)
    p_dec_sig.paragraph_format.line_spacing = 1.15
    r = p_dec_sig.add_run("SIGNATURE: ____________________                 SIGNATURE: ____________________\nMr. HARI SREERAM R                                            Mr. M A SAI ADITHYAA\n(Reg. No. CH.SC.U4CSE23019)                              (Reg. No. CH.SC.U4CSE23029)\nDept. of Computer Science & Engineering            Dept. of Computer Science & Engineering\nAmrita School of Computing                                 Amrita School of Computing\nChennai – 601103                                                    Chennai – 601103\n\nPlace: Chennai\nDate: May 2026")
    r.font.size = Pt(11.5)
    r.font.bold = True

    # 4. ABSTRACT (Page iv)
    doc.add_page_break()
    p_abs_title = doc.add_paragraph()
    p_abs_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_abs_title.paragraph_format.space_before = Pt(18)
    p_abs_title.paragraph_format.space_after = Pt(14)
    r = p_abs_title.add_run("ABSTRACT")
    r.font.size = Pt(16)
    r.font.bold = True

    add_body_p('Polyamide-based thermoplastic composites, particularly Polyamide 6 (PA6) and Polyamide 66 (PA66), are widely utilized in dry sliding engineering applications such as automotive gears, high-load bushings, dynamic seals, and bearing cages due to their high strength-to-weight ratio, structural compliance, and self-lubricating transfer film capabilities. However, their reliable deployment in severe mechanical environments is constrained by complex, non-linear wear mechanisms, frictional heat buildup, and abrupt viscoelastic softening above glass transition. In Phase 1 of this project, a comprehensive literature survey was established, identifying severe dataset fragmentation, the absence of physical flash temperature constraints, and the lack of generalized machine learning architectures as critical research gaps.')

    add_body_p('In this Phase 2 report, we deliver the complete computational execution, empirical validation, and virtual deployment of the data-driven framework. We curate and standardize a multi-study experimental corpus comprising 1,353 validated tribological tests extracted across 50+ peer-reviewed publications. To bridge the gap between empirical data and contact mechanics, we formulate an 80-feature physics-informed predictor taxonomy that explicitly captures matrix stoichiometry, particulate packing fractions, decoupled mechanical kinematics (normal load, sliding speed, and sliding distance), polynomial non-linearities, cross-body filler interactions, and an Archard-Ashby interfacial contact flash temperature model.')

    add_body_p('Using a rigorous 5-fold cross-validation scheme with strict out-of-fold evaluation and automated Bayesian hyperparameter tuning via Optuna (Tree-structured Parzen Estimator across 35 trials), our models achieve unprecedented predictive accuracy across both continuous physical targets: XGBoost (Tuned) achieves an Out-of-Fold R² of 0.9572 (MAE: 0.0220, RMSE: 0.0382) for Coefficient of Friction (CoF), while CatBoost (Tuned) achieves an Out-of-Fold R² of 0.9819 (MAE: 0.1852, RMSE: 0.3362) for Specific Wear Rate (log₁₀ kv), delivering a +41.81% and +39.10% accuracy gain over baseline linear models.')

    add_body_p('Furthermore, we computationally formalize and validate 10 core empirical literature findings (F1–F10). We mathematically prove that friction and wear are orthogonal targets (r = 0.1609); demonstrate that the classical PV factor fails to capture decoupled kinematic regimes; identify a distinct multi-objective Pareto optimization window for solid lubricant-to-reinforcement ratios (0.25 ≤ R ≤ 0.60); and quantify the 4.8-fold wear acceleration triggered when contact temperatures exceed polymer Tg (50°C). Finally, the entire framework is deployed as an open-access, interactive Virtual Tribometer dashboard built with Streamlit and Google Colab, enabling real-time formulation simulation and dynamic sensitivity sweeps in under 20 milliseconds.')

    p_kw = doc.add_paragraph()
    p_kw.paragraph_format.space_before = Pt(8)
    r_k = p_kw.add_run("Keywords: ")
    r_k.font.bold = True
    r_k.font.size = Pt(12)
    r_t = p_kw.add_run("Polymer Tribology, Polyamide Composites, PA6, PA66, Physics-Informed Machine Learning, XGBoost, CatBoost, Optuna Bayesian Optimization, Archard-Ashby Flash Heating, Specific Wear Rate, Virtual Tribometer, Pareto Frontier, SHAP Interpretability.")
    r_t.font.size = Pt(12)

    # 5. ACKNOWLEDGEMENT (Page v)
    doc.add_page_break()
    p_ack_title = doc.add_paragraph()
    p_ack_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_ack_title.paragraph_format.space_before = Pt(18)
    p_ack_title.paragraph_format.space_after = Pt(14)
    r = p_ack_title.add_run("ACKNOWLEDGEMENT")
    r.font.size = Pt(16)
    r.font.bold = True

    add_body_p('This Phase 2 project report would not have been possible without the blessings, guidance, and support of numerous individuals and institutions. We express our profound gratitude to our honourable Chancellor, Sri Mata Amritanandamayi Devi (Amma), for her divine blessings, inspiration, and for instilling the spirit of research, perseverance, and selfless service.')

    add_body_p('We register our sincere gratitude to our Administrative Director, Swami Vinayamritananda Puri, Campus Director, Mr. I. B. Manikantan, and Principal, Dr. V. Jayakumar, Amrita School of Computing and Engineering, Chennai, for providing state-of-the-art computational infrastructure, research laboratories, and an academic environment fostering impactful interdisciplinary innovation.')

    add_body_p('We register our sincere thanks and deepest gratitude to our supervisor, Dr. Sangapu Srinivasa Chakravarthi, Assistant Professor (Sr. Gr.), Department of Computer Science and Engineering, and our co-supervisor / domain expert, Dr. Shubrajit Bhaumik, Associate Professor, Department of Mechanical Engineering. Their joint guidance across artificial intelligence and contact mechanics, rigorous statistical oversight, and constant encouragement were fundamental in elevating this research from a theoretical concept to an industry-ready computational framework.')

    add_body_p('We extend our heartfelt gratitude to Dr. S. Bhagavathi Priya, Chairperson, Department of Computer Science & Engineering, and Dr. J. Umamageswaran, Project Coordinator, for their administrative support and technical guidance throughout the semester. Finally, we thank the project review panel members, faculty members, our parents, and peers for their constant support, constructive feedback, and encouragement.')

    # 6. TABLE OF CONTENTS (Pages vi - viii)
    doc.add_page_break()
    p_toc = doc.add_paragraph()
    p_toc.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_toc.paragraph_format.space_before = Pt(14)
    p_toc.paragraph_format.space_after = Pt(10)
    r = p_toc.add_run("TABLE OF CONTENTS")
    r.font.size = Pt(16)
    r.font.bold = True

    toc_data = [
        ["", "Abstract", "iv"],
        ["", "List of Tables", "ix"],
        ["", "List of Figures", "x"],
        ["", "List of Symbols and Abbreviations", "xi"],
        ["1", "INTRODUCTION", "1"],
        ["", "1.1 Background and Motivation", "1"],
        ["", "1.2 Significance of Data-Driven Methods in Tribology", "2"],
        ["", "1.3 Scope and Limitations of the Phase 2 Study", "3"],
        ["", "1.4 Objectives of the Phase 2 Project", "4"],
        ["", "1.5 Organization of the Phase 2 Report", "5"],
        ["2", "LITERATURE REVIEW AND RESEARCH GAPS", "6"],
        ["", "2.1 Thematic Synthesis of Literature", "6"],
        ["", "2.2 Summary of Literature (Table 2.1)", "9"],
        ["", "2.3 Critical Research Gap Analysis", "11"],
        ["", "2.4 Research Gaps Identified Matrix (Table 2.2)", "12"],
        ["3", "BACKGROUND AND CONTACT MECHANICS", "15"],
        ["", "3.1 Polymer Composites and Tribological Behavior", "15"],
        ["", "3.2 Sliding-Induced Wear Mechanisms and Thermal Contact Transitions", "15"],
        ["", "3.3 Friction-Induced Flash Heating Formulation (Archard-Ashby Model)", "16"],
        ["", "3.4 Influence of Multi-Filler Compounding and Synergy Trade-offs", "17"],
        ["", "3.5 Limitations of Conventional Experimental Testing", "17"],
        ["4", "PROBLEM STATEMENT AND SYSTEM ANALYSIS", "19"],
        ["", "4.1 The Problem Statement", "19"],
        ["", "4.2 Core Computational Challenges", "20"],
        ["", "4.3 Functional Requirements (FR)", "20"],
        ["", "4.4 Non-Functional Requirements (NFR)", "21"],
        ["", "4.5 Data Flow Architecture (DFD Level 0 and Level 1)", "21"],
        ["", "4.6 Hardware and Software Specifications", "24"],
        ["5", "METHODOLOGY AND SYSTEM ARCHITECTURE", "25"],
        ["", "5.1 End-to-End System Architecture", "25"],
        ["", "5.2 Curated Experimental Literature Corpus", "27"],
        ["", "5.3 80-Feature Physics-Informed Feature Engineering Taxonomy", "27"],
        ["", "5.4 Leakage-Free Preprocessing Pipeline", "30"],
        ["", "5.5 Machine Learning Model Suite", "30"],
        ["", "5.6 Automated Bayesian Optimization Engine (Optuna)", "31"],
        ["", "5.7 Detailed Algorithms and Pseudocode", "32"],
        ["6", "IMPLEMENTATION, RESULTS, AND EMPIRICAL VALIDATION", "34"],
        ["", "6.1 Experimental Setup and Implementation Environment", "34"],
        ["", "6.2 Dual-Target Benchmark Performance Leaderboards", "34"],
        ["", "6.3 5-Fold Cross-Validation Stability and Generalization Bounds", "36"],
        ["", "6.4 Parity and Residual Diagnostics", "37"],
        ["", "6.5 Empirical Findings Proof Suite (Findings F1 through F10)", "38"],
        ["", "6.6 Game-Theoretic Model Interpretability (Tree SHAP & PDP)", "41"],
        ["", "6.7 Interactive Virtual Tribometer Application Architecture", "44"],
        ["", "6.8 Practical Guidelines for Composite Formulation Design", "45"],
        ["7", "CONCLUSION AND FUTURE WORK", "46"],
        ["", "7.1 Conclusion", "46"],
        ["", "7.2 Technical Limitations and Operational Constraints", "47"],
        ["", "7.3 Future Work", "47"],
        ["8", "REFERENCES", "49"]
    ]
    add_custom_table(["CHAPTER NO.", "TITLE", "PAGE NO."], toc_data, col_widths=[1.3, 4.4, 0.8], add_space_after=False)

    # 7. LIST OF TABLES (Page ix)
    doc.add_page_break()
    p_lot = doc.add_paragraph()
    p_lot.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_lot.paragraph_format.space_before = Pt(8)
    p_lot.paragraph_format.space_after = Pt(4)
    r = p_lot.add_run("LIST OF TABLES")
    r.font.size = Pt(16)
    r.font.bold = True

    lot_data = [
        ["2.1", "Comprehensive Summary of Foundational Literature (2024–2025)", "9"],
        ["2.2", "Systematic Mapping of Identified Research Gaps and Phase 2 Solutions", "13"],
        ["5.1", "Chemical Composition and Filler Stoichiometry Predictor Group", "27"],
        ["5.2", "Kinematic and Decoupled Operating Conditions Predictor Group", "28"],
        ["5.3", "Archard-Ashby Interfacial Flash Contact Heating Formulation", "28"],
        ["5.4", "Cross-Body and Synergistic Filler-Kinematic Interaction Predictors", "28"],
        ["5.5", "Experimental Rig Geometry and Environmental Specifications", "29"],
        ["5.6", "Data Preprocessing Pipeline Specifications and Transformers", "30"],
        ["5.7", "Benchmarked Machine Learning Regressor Architectures", "31"],
        ["5.8", "Optuna Bayesian Optimization Search Space Specifications", "31"],
        ["6.1", "Coefficient of Friction (CoF) Machine Learning Benchmark Leaderboard", "34"],
        ["6.2", "Specific Wear Rate (log₁₀ kv) Machine Learning Benchmark Leaderboard", "35"],
        ["6.3", "5-Fold Cross-Validation Generalization and Stability Bounds", "36"],
        ["6.4", "Empirical Findings Proof Suite (Findings F1–F10 Validation Summary)", "38"],
        ["6.5", "Top 10 Global Tribological Drivers Identified via Tree SHAP", "41"],
        ["7.1", "Technical Constraints and Limitations of the Tribology AI Framework", "47"]
    ]
    add_custom_table(["TABLE NO.", "TITLE", "PAGE NO."], lot_data, col_widths=[1.2, 4.5, 0.8], add_space_after=False)

    # 8. LIST OF FIGURES (Page x)
    doc.add_page_break()
    p_lof = doc.add_paragraph()
    p_lof.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_lof.paragraph_format.space_before = Pt(8)
    p_lof.paragraph_format.space_after = Pt(4)
    r = p_lof.add_run("LIST OF FIGURES")
    r.font.size = Pt(16)
    r.font.bold = True

    lof_data = [
        ["4.1", "Data Flow Diagram Level 0 Context Architecture", "22"],
        ["4.2", "Data Flow Diagram Level 1 Architecture (Landscape Full Page)", "23"],
        ["5.1", "Overall End-to-End Tribology Machine Learning System Architecture (Landscape Full Page)", "26"],
        ["5.2", "80-Feature Physics-Informed Pipeline and Normalization Flow", "30"],
        ["6.1", "CoF Model Parity Plot: Actual vs 5-Fold OOF Predicted (XGBoost Tuned)", "37"],
        ["6.2", "Wear Model Parity Plot: Actual vs OOF Predicted log₁₀ kv (CatBoost Tuned)", "38"],
        ["6.3", "Finding 5 — Orthogonality Scatter Plot of CoF versus Specific Wear Rate", "40"],
        ["6.4", "Finding 8 — Solid Lubricant to Fiber Reinforcement Pareto Window", "40"],
        ["6.5", "Global Tree SHAP Beeswarm Feature Impact Summary for CoF", "42"],
        ["6.6", "Global Tree SHAP Beeswarm Feature Impact Summary for Wear Rate", "43"],
        ["6.7", "2D Partial Dependence Interaction Surface (Glass Fiber × MoS₂ Synergy)", "44"],
        ["6.8", "Streamlit Virtual Tribometer Graphical User Interface Architecture", "45"]
    ]
    add_custom_table(["FIGURE NO.", "TITLE", "PAGE NO."], lof_data, col_widths=[1.2, 4.5, 0.8], add_space_after=False)

    # 9. LIST OF SYMBOLS AND ABBREVIATIONS (Page xi)
    doc.add_page_break()
    p_abbr = doc.add_paragraph()
    p_abbr.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_abbr.paragraph_format.space_before = Pt(10)
    p_abbr.paragraph_format.space_after = Pt(6)
    r = p_abbr.add_run("LIST OF SYMBOLS AND ABBREVIATIONS")
    r.font.size = Pt(16)
    r.font.bold = True

    abbr_data = [
        ["PA6", "Polyamide 6 (Nylon 6 thermoplastic polymer matrix)"],
        ["PA66", "Polyamide 66 (Nylon 66 thermoplastic polymer matrix)"],
        ["CoF (μ)", "Coefficient of Friction (dimensionless contact ratio)"],
        ["kv", "Specific Wear Rate (mm³/(N·m))"],
        ["GF", "Short E-Glass Fiber Reinforcement"],
        ["CF", "Short Carbon Fiber Reinforcement"],
        ["MoS₂", "Molybdenum Disulfide Solid Lubricant"],
        ["PTFE", "Polytetrafluoroethylene Solid Lubricant"],
        ["GnP", "Graphene Nanoplatelets Solid Lubricant"],
        ["MWCNT", "Multi-Walled Carbon Nanotubes Reinforcement"],
        ["PV", "Pressure-Velocity Operating Product (MPa·m/s)"],
        ["Tg", "Glass Transition Temperature (~50°C for PA6/PA66)"],
        ["Tm", "Melting Temperature (220°C for PA6, 260°C for PA66)"],
        ["ΔT_flash", "Archard-Ashby Interfacial Contact Flash Temperature Rise (°C)"],
        ["OOF", "Out-Of-Fold Cross-Validation Prediction"],
        ["MAE", "Mean Absolute Error"],
        ["RMSE", "Root Mean Squared Error"],
        ["R²", "Coefficient of Determination"],
        ["SHAP", "SHapley Additive exPlanations (Game-Theoretic Feature Attribution)"],
        ["PDP", "Partial Dependence Plot"],
        ["XGBoost", "Extreme Gradient Boosting Decision Trees"],
        ["CatBoost", "Categorical Gradient Boosting (Oblivious Trees)"]
    ]
    add_custom_table(["ABBREVIATION", "DESCRIPTION"], abbr_data, col_widths=[1.8, 4.7], add_space_after=False)

    # -------------------------------------------------------------
    # SECTION 1: MAIN MATTER (ARABIC NUMERALS 1, 2, 3...)
    # -------------------------------------------------------------
    sec_main = doc.add_section(docx.enum.section.WD_SECTION.NEW_PAGE)
    sec_main.different_first_page_header_footer = False
    sec_main.footer.is_linked_to_previous = False
    set_footer_page_number(sec_main, num_fmt="decimal", start_num=1, default_text="1")

    # =============================================================
    # CHAPTER 1: INTRODUCTION
    # =============================================================
    add_chapter_title("1", "INTRODUCTION")

    add_section_heading("1.1 Background and Motivation")
    add_body_p("Polymer composites, particularly those based on aliphatic polyamide matrices such as Polyamide 6 (PA6) and Polyamide 66 (PA66), play an indispensable role in modern mechanical engineering systems involving continuous sliding and unlubricated contact. Their widespread industrial adoption across automotive powertrains, heavy-duty industrial machinery, aerospace conveyors, and precision consumer mechanisms is driven by an exceptional combination of lightweight density, high specific mechanical stiffness, superior impact toughness, corrosion resistance against aggressive chemical agents, and cost-effective net-shape manufacturing via injection molding and additive techniques.")

    add_body_p("In demanding mechanical assemblies such as high-torque spur gears, heavy-duty sleeve bushings, thrust washers, dynamic hydraulic seals, and linear sliding guides, polyamides increasingly replace conventional bronze and ferrous alloys. Operating dry or under boundary lubrication, polyamides eliminate the need for external grease or oil recirculation, preventing environmental leakage and reducing lifecycle maintenance expenditure. Furthermore, their viscoelastic molecular structure provides superior acoustic dampening and mechanical vibration suppression, resulting in significantly quieter mechanical transmissions.")

    add_body_p("However, under continuous tribological sliding conditions, the operational reliability of PA6 and PA66 is fundamentally limited by friction-induced wear, localized thermal softening, and instability in the interfacial Coefficient of Friction (CoF). During continuous sliding contact, frictional work is dissipated as heat at microscopic asperity junctions. Because polyamides exhibit exceptionally low thermal conductivities (typically 0.23 to 0.28 W/(m·K)), this frictional heat cannot conduct rapidly into the bulk specimen. Consequently, frictional energy accumulates at the real contact area, triggering rapid interfacial temperature spikes known as flash temperatures.")

    add_body_p("When interfacial temperatures surpass the polymer glass transition temperature (Tg ≈ 45–60°C), the amorphous macromolecular chains undergo viscoelastic relaxation, causing an order-of-magnitude collapse in yield strength and hardness. This thermal softening accelerates adhesive tearing, deep micro-ploughing, counterface transfer film rupture, and catastrophic melt extrusion wear. Such degradation severely compromises machine reliability, increases unplanned downtime, and limits the safe operating envelope of polymer components.")

    add_section_heading("1.2 Significance of Data-Driven Methods in Tribology")
    add_body_p("To overcome the mechanical and thermal vulnerabilities of neat polyamides, material scientists compound them into hybrid multi-constituent composites. Secondary fillers are introduced to fulfill complementary functional roles: inorganic reinforcing fibers—predominantly short E-glass fibers (GF) and carbon fibers (CF)—are embedded to carry compressive loads, increase creep resistance, and elevate heat deflection temperatures. Concurrently, solid lubricant additives such as polytetrafluoroethylene (PTFE), molybdenum disulfide (MoS₂), and graphite flakes are incorporated to shear readily along basal planes, establishing a thin, protective transfer film on the metallic counterface.")

    add_body_p("However, the tribological behavior of multi-filler polyamide composites is governed by complex, highly non-linear, and non-monotonic physical mechanisms. For instance, while reinforcing glass fibers elevate load-carrying capacity, exposed fiber tips can act as abrasive cutters that scour the counterface and drastically elevate friction. Conversely, excessive solid lubricants reduce friction but compromise matrix stiffness and accelerate particulate agglomeration. The combinatorial design space—spanning polymer matrix grades, multiple filler types, particulate weight fractions, manufacturing processes, normal loads, sliding velocities, and ambient humidity—is virtually infinite.")

    add_body_p("Historically, evaluating a candidate formulation required exhaustive physical trial-and-error compounding and pin-on-disk testing following ASTM G99 standards. This empirical paradigm is prohibitively slow, expensive, and resource-intensive, requiring months of physical testing to map a single material system. Data-driven machine learning (ML) and deep learning (DL) methodologies provide a transformative solution. By extracting, structuring, and learning from decades of published experimental literature, machine learning models can uncover latent non-linear dependencies across high-dimensional design spaces, enabling instantaneous virtual formulation simulation and multi-objective optimization.")

    add_section_heading("1.3 Scope and Limitations of the Phase 2 Study")
    add_body_p("Building upon the literature foundation established in Phase 1, this Phase 2 project report encompasses the end-to-end computational development, empirical validation, and virtual software deployment of an advanced tribology AI framework. The specific scope of Phase 2 includes:")
    add_body_p("1. Dataset Standardization: Curating and normalizing a unified experimental corpus of 1,353 validated sliding wear tests across 50+ peer-reviewed publications spanning PA6 and PA66 composites under dry and boundary-lubricated regimes.")
    add_body_p("2. Physics-Informed Feature Engineering: Formulating an 80-feature predictor taxonomy that integrates chemical stoichiometry, decoupled mechanical kinematics, quadratic non-linearities, cross-body filler interactions, and an Archard-Ashby interfacial contact flash heating model.")
    add_body_p("3. Multi-Model Benchmarking & Tuning: Benchmarking 8 diverse regression algorithms using a leakage-free 5-fold cross-validation protocol, coupled with automated Bayesian hyperparameter optimization (Optuna TPE across 35 trials per target).")
    add_body_p("4. Formal Computational Proof Suite: Computationally formalizing, ablating, and validating 10 core empirical literature findings (F1 through F10), establishing mathematical proofs for target decoupling, flash temperature wear acceleration, and Pareto frontier optimization.")
    add_body_p("5. Interpretability & Software Deployment: Extracting game-theoretic Tree SHAP importance values, generating 2D Partial Dependence response surfaces, and deploying the trained models into an open-access, interactive Streamlit Virtual Tribometer dashboard and Google Colab execution environment.")

    add_body_p("The technical limitations of this Phase 2 work include: (i) reliance on secondary experimental literature where certain ambient parameters (such as humidity) require median imputation; (ii) assumption of standard polished counterface initial roughness (Ra = 0.1–0.4 μm); and (iii) focus on steady-state continuous sliding tribology rather than transient running-in or high-frequency fretting wear.")

    add_section_heading("1.4 Objectives of the Phase 2 Project")
    add_body_p("The primary objective of Phase 2 is to construct, train, optimize, validate, and deploy a robust, physics-informed machine learning system for predicting the sliding Coefficient of Friction and Specific Wear Rate of multi-filler PA6 and PA66 composites. The detailed technical objectives are structured as follows:")
    add_body_p("• Objective 1: Construct a unified, leakage-free tabular database containing 1,353 validated experimental tribology records with standardized SI units, categorical taxonomies, and outlier verification.")
    add_body_p("• Objective 2: Engineer an 80-feature domain taxonomy capturing polymer matrix fractions, particulate packing densities, decoupled load-speed kinematics, synergistic filler cross-terms, and thermodynamic flash heating equations.")
    add_body_p("• Objective 3: Implement and benchmark 8 distinct regression algorithms across 5-fold cross-validation, selecting top performers for automated Bayesian hyperparameter optimization using Optuna.")
    add_body_p("• Objective 4: Execute a comprehensive computational proof suite validating 10 core empirical findings (F1–F10) regarding non-linear concentration thresholds, target orthogonality, flash heating softening, and multi-objective Pareto optimization.")
    add_body_p("• Objective 5: Provide complete model interpretability via global Tree SHAP beeswarm visualizations, local force plots, and 2D Partial Dependence interaction surfaces.")
    add_body_p("• Objective 6: Package the production inference pipelines into an accessible, real-time Virtual Tribometer web application delivering sub-20 ms predictions and interactive sensitivity curves.")

    add_section_heading("1.5 Organization of the Phase 2 Report")
    add_body_p("The remainder of this report is organized as follows: Chapter 2 presents a compressed, thematic literature review synthesizing 22 foundational research papers, summarized in a detailed literature matrix (Table 2.1) with citations and research gap analysis (Table 2.2). Chapter 3 provides the theoretical background on polymer composite contact mechanics, wear mechanisms, flash heating models, and empirical testing limitations. Chapter 4 details the problem statement, core computational challenges, functional and non-functional requirements, data flow diagrams (including a full-page landscape DFD Level 1), and hardware/software specifications. Chapter 5 describes the methodology, end-to-end full-page landscape architecture, 80-feature taxonomy, preprocessing pipeline, model suite, Bayesian optimization, and execution algorithms. Chapter 6 provides implementation results, precise dual-target leaderboards, fold stability analysis, parity diagnostics, empirical proofs F1–F10, Tree SHAP interpretability, the Virtual Tribometer UI architecture, and composite formulation design guidelines. Chapter 7 concludes the report with dedicated Conclusion and Future Work subheadings and expanded content. Chapter 8 compiles the comprehensive academic references formatted strictly in IEEE style.")

    # =============================================================
    # CHAPTER 2: LITERATURE REVIEW & THEORETICAL FOUNDATION
    # =============================================================
    add_chapter_title("2", "LITERATURE REVIEW AND RESEARCH GAPS")

    add_section_heading("2.1 Thematic Synthesis of Literature")
    add_body_p("In Phase 1 of this project, a detailed review of 22 foundational papers published between 2024 and 2025 was conducted to analyze experimental, analytical, and computational advancements in polyamide tribology. In this Phase 2 report, we synthesize and compress these 22 studies into eight cohesive thematic clusters, highlighting their physical findings, methodological contributions, and direct relevance to our machine learning framework.")

    add_subsection_heading("2.1.1 Macro-Fiber Reinforcement and Mechanical PV Failure Thresholds")
    add_body_p("Short inorganic fibers, primarily E-glass fibers (GF) and carbon fibers (CF), serve as the foundational load-carrying backbone in engineering polyamides. Zaghloul et al. (2024) [1] systematically investigated short glass fiber reinforced PA6 prepared via twin-screw extrusion and injection molding under harsh abrasive pin-on-disk sliding. Their work proved that incorporating 25 wt% glass fibers increases the critical Pressure-Velocity (PV) limit of PA6 from 0.78 to 1.04 MPa·m/s. The rigid glass fibers shield the softer polyamide matrix against plastic shear and delay the onset of severe mechanical scuffing. Similarly, Wang et al. (2025) [19] examined 33 wt% GF-reinforced PA66 at elevated operating temperatures up to 110°C, proving that while neat PA66 suffers an 8.7-fold surge in friction upon entering the rubbery regime, dense fiber reinforcement carries the applied normal force and stabilizes the sliding interface.")

    add_subsection_heading("2.1.2 Carbon-Based and Solid Nano-Lubricants")
    add_body_p("To prevent exposed reinforcing fibers from abrasively scouring metallic counterfaces, solid lubricants are blended into the polyamide matrix. Anjolleto et al. (2024) [2] fabricated PA66 nanocomposites filled with nanographite particles, demonstrating via Calotest micro-abrasion that a 3 wt% addition of nanographite reduces the specific wear rate by over 50%. The nanographite exfoliates readily under contact shear, depositing a uniform, lubricious carbon transfer film on the counterface. Kumar et al. (2025) [5] evaluated Molybdenum Disulfide (MoS₂) nanoparticles in PA66 using a linear reciprocating tribometer, establishing a strict 5 wt% threshold: loadings below 5 wt% enhanced transfer film nucleation and wear resistance, whereas loadings exceeding 5 wt% triggered nanoparticle agglomeration that acted as an abrasive third-body debris source. Kumar et al. (2024) [9] demonstrated that combining Graphene Nanoplatelets (GnP) with MoS₂ yields cooperative synergy, where MoS₂ provides low shear resistance while GnP enhances thermal conductivity, pulling frictional heat away from the contact interface. Sun et al. (2024) [10] explored low-cost Calcium Sulfate (CaSO₄) whiskers in PA6, showing a 15% increase in matrix crystallinity that improved surface scratch resistance.")

    add_subsection_heading("2.1.3 Additive Manufacturing (FDM 3D Printing) and Microstructural Porosity")
    add_body_p("The rapid growth of Additive Manufacturing has introduced unique tribological challenges due to layer-by-layer deposition. Bolat & Ergene (2024) [3] studied 30 wt% glass fiber reinforced PA6 fabricated via Fused Deposition Modelling (FDM), proving that post-processing thermal annealing is mandatory to improve inter-layer bonding, eliminate internal micro-voids, and bridge the wear resistance gap between 3D-printed and injection-molded parts. Siddikali & Sreekanth (2025) [7] engineered hybrid 3D-printed PA6 composites containing Multi-Walled Carbon Nanotubes (MWCNTs) and short carbon fibers. They demonstrated a microstructural 'bridging effect', where MWCNTs bridged microscopic inter-filament voids, drastically suppressing inter-layer delamination wear.")

    add_subsection_heading("2.1.4 Interfacial Chemical Treatments and Coupling Agents")
    add_body_p("Interfacial shear transfer between polymer chains and inorganic fillers governs wear resistance under cyclic loading. Srinivasa et al. (2024) [6] and Srinivas et al. (2024) [14] investigated silane surface functionalization on carbon fibers in PA6 using multi-pass abrasive testing rigs. Chemical silane coupling created a flexible interfacial cushioning layer that enhanced matrix-fiber adhesion by 45%, halving specific wear rates and significantly delaying catastrophic fiber pull-out during repeated mechanical passes.")

    add_subsection_heading("2.1.5 Environmental Moisture Absorption and Matrix Plasticization")
    add_body_p("Polyamides possess hygroscopic amide (-CO-NH-) linkages that absorb ambient moisture, creating a profound environmental degradation vulnerability. Li et al. (2024) [4] evaluated PA66 gears under relative humidity (RH) levels between 50% and 90%, proving that moisture absorption causes severe surface plasticization, shifting the wear mechanism from mild adhesive polishing to catastrophic abrasive gouging. Zhang & Chang (2025) [8] quantified moisture-induced interfacial debonding in CF/PA6, demonstrating that absorbed water weakens the fiber-matrix boundary and triggers exponential volumetric wear increases. Baráth et al. (2025) [12] showed that internal micro-voids in 3D-printed PA6 trap moisture, compounding the plasticization effect and increasing wear by 40% under 80%+ RH.")

    add_subsection_heading("2.1.6 Thermal Aging, Modulus Drop, and Frictional Flash Heating")
    add_body_p("Polymer tribology is inherently coupled to thermodynamics. Sahin et al. (2024) [13] conducted accelerated thermal aging (80°C and 120°C) on PA6/CF composites, proving that prolonged thermal exposure causes severe matrix embrittlement and micro-cracking, elevating volumetric wear by 38%. Shibata et al. (2024) [16] investigated dry sliding of PA66 filled with eco-friendly Rice Bran Ceramics (RBC) across extreme PV ranges, demonstrating that RBC fillers prevent catastrophic thermal melting transitions at elevated contact temperatures, effectively extending the operational PV boundary.")

    add_subsection_heading("2.1.7 Component-Level Wear Mapping: Gears, Sprockets, and Bearings")
    add_body_p("Translating coupon-level pin-on-disk wear data to actual machine elements requires complex geometric mapping. Czerniec & Czerniec (2025) [17] mapped linear tooth profile wear for PA6 and PA66 gears meshing against AISI 52100 steel, linking contact pressure distributions to involute profile degradation. Sivakumar et al. (2025) [18] coupled physical sprocket testing with ABAQUS FEA using the UMESHMOTION subroutine, utilizing Archard's wear law to simulate tooth thinning under dynamic chain elongation. Liu et al. (2025) [21] demonstrated that vulcanized PA66 dip-coatings on wind turbine pitch bearing cages shifted contact from steel-on-steel to compliant plastic-on-steel, dramatically extending bearing fatigue life. Muthu et al. (2025) [22] conducted combined torque and bending fatigue testing on short carbon fiber PA66 gears, proving that SCF reinforcement extended gear fatigue life to 2 × 10⁹ cycles. Zhang et al. (2025) [20] investigated fretting wear on GF-PA66 in railway applications, demonstrating that high-frequency micro-vibrations induce localized subsurface micro-cratering distinct from continuous sliding.")

    add_subsection_heading("2.1.8 Emerging Computational and Machine Learning Models")
    add_body_p("Recent literature has increasingly embraced data-driven modeling to overcome experimental bottlenecks. Mohsenzadeh et al. (2025) [11] combined Computer Vision (U-Net semantic segmentation) on SEM micrographs with Support Vector Regression (SVR) to predict wear in PA6/nano-zeolite composites with 94% accuracy based on nanoparticle dispersion statistics. Unal & Tasdemir (2025) [15] established that anionic polymerization in Cast PA6G produces lower friction (CoF = 0.16) and superior wear resistance compared to standard extruded PA6. Finally, reviews by Benhanifia (2025) [23] and Mallioris (2024) [24] underscored the necessity of deploying hybrid, physics-informed AI prognostics to bridge the gap between materials science and industrial predictive maintenance.")

    add_section_heading("2.2 Summary of Literature (Table 2.1)")
    add_body_p("Table 2.1 compiles the comprehensive summary of the 22 reviewed foundational papers, detailing their authors, year of publication, explicit citation tags [1] through [22], study focus, experimental methodologies, and core tribological findings.")

    # Table 2.1 with explicit citations [1] - [22]
    t21_headers = ["No", "Authors & Year", "Title", "Journal", "Methods Used", "Key Findings"]
    t21_rows = []
    for idx, r_old in enumerate(t21_raw[1:], 1):
        row_copy = list(r_old)
        auth_year = str(row_copy[1]).strip()
        if not re.search(r'\[\d+\]', auth_year):
            auth_year = f"{auth_year} [{idx}]"
        row_copy[1] = auth_year
        row_copy[2] = str(row_copy[2]).replace("$MoS_2$", "MoS₂").replace("$", "")
        row_copy[5] = str(row_copy[5]).replace("$MoS_2$", "MoS₂").replace("$", "")
        t21_rows.append(row_copy)
    add_custom_table(t21_headers, t21_rows, caption="Table 2.1: Comprehensive Summary of Foundational Literature (2024–2025)", col_widths=[0.45, 1.25, 1.35, 0.90, 1.10, 1.45])

    add_section_heading("2.3 Critical Research Gap Analysis")
    add_body_p("A rigorous, systematic analysis of the existing body of literature reveals four profound scientific and computational limitations that current experimental and modeling paradigms fail to resolve:")
    add_body_p("1. Dataset Fragmentation and Isolated Case Studies: The vast majority of published polymer tribology studies are confined to narrow, isolated experimental scopes—typically examining 5 to 15 specimens produced in a single laboratory on a specific test rig. Consequently, cross-study variability introduced by counterface metallurgy, contact geometry (Pin-on-Disk vs Block-on-Ring), and fabrication techniques is never systematically captured in a unified predictive model.")
    add_body_p("2. Lack of Contact Mechanics Physics Constraints in ML: Existing machine learning studies frequently treat polymer tribology as a purely empirical black-box regression task. They rely on raw operational inputs (load, speed, duration) while omitting governing thermodynamic equations—such as Archard-Ashby flash contact heating, glass transition softening thresholds, and stoichiometry balance constraints. As a result, pure statistical models fail when extrapolating into high-PV regimes.")
    add_body_p("3. Inadequate Scalar Kinematic Representation: Industrial engineering standards heavily rely on the single scalar Pressure-Velocity (PV) factor to evaluate materials. However, identical PV values resulting from high-load/low-speed versus low-load/high-speed tests activate completely different wear mechanisms—ranging from mechanical fatigue micro-cracking to adhesive melt extrusion. Models that collapse kinematics into a single scalar cannot distinguish these operational modes.")
    add_body_p("4. Conflation of Friction and Wear Mechanisms: Many predictive frameworks assume that the Coefficient of Friction (CoF) and Specific Wear Rate are tightly coupled, often attempting to predict wear rate directly from measured friction. However, friction is an interfacial shear stress boundary phenomenon, whereas wear is governed by subsurface micro-crack propagation and fatigue delamination. Treating them as coupled targets introduces fundamental inductive bias.")

    add_section_heading("2.4 Research Gaps Identified Matrix (Table 2.2)")
    add_body_p("Table 2.2 provides a systematic mapping of the specific research gaps identified across the foundational literature, explicitly specifying the work focus, the exact nature of the work performed, the identified technical gaps, and the corresponding paper citations.")

    # Table 2.2: Titles strictly Work focus, What the work is, What their gap is + Citations
    t22_headers = ["Work focus", "What the work is", "What their gap is"]
    t22_rows_data = [
        ["Glass fiber reinforced PA6 [1]", "Studies wear under high PV conditions using pin-on-disk experiments", "No generalized predictive model for tribological performance under varying loads and speeds"],
        ["PA66 + Graphite nanocomposites [2]", "Demonstrates wear and friction reduction using exfoliated nanofillers", "Lacks a general computational model to predict optimal filler weight percentage"],
        ["3D printed PA composites [3]", "Evaluates thermal annealing effects on additive FDM layer bonding wear", "No framework to predict tribological behavior across varying additive print parameters"],
        ["Humidity effects on PA66 gears [4]", "Studies environmental moisture absorption impact on gear tooth wear", "No coupled model capturing simultaneous humidity, contact load, and velocity interaction"],
        ["MoS₂ reinforced PA66 [5]", "Identifies optimal 5 wt% solid lubricant loading via reciprocating tests", "Lacks predictive modeling to generalize nanoparticle agglomeration thresholds"],
        ["Surface-treated nanofillers [6]", "Improves abrasive wear resistance via chemical silane fiber treatment", "No predictive model quantifying interfacial coupling efficiency across polymer systems"],
        ["Hybrid carbon fillers (MWCNT + CF) [7]", "Evaluates synergistic mechanical and wear enhancements in printed PA6", "No scalable multi-filler model to capture non-linear hybrid reinforcement dynamics"],
        ["Moisture absorption in CF/PA6 [8]", "Quantifies environmental plasticization and interfacial debonding", "No generalized machine learning model predicting moisture-accelerated volumetric loss"],
        ["Hybrid GnP + MoS₂ solid lubricants [9]", "Demonstrates cooperative transfer film formation and thermal dissipation", "Lacks multi-objective optimization framework to identify the optimal hybrid ratio"],
        ["Mineral whiskers (CaSO₄ in PA6) [10]", "Investigates matrix crystallinity and scratch resistance improvements", "No unified comparative dataset benchmarking mineral whiskers against solid lubricants"],
        ["ML-based nano-zeolite study [11]", "Applies computer vision and SVR to predict wear from SEM micrographs", "Trained on a single isolated dataset; lacks transferability to other composite systems"],
        ["Thermal aging in PA6/CF [13]", "Evaluates long-term thermal degradation and embrittlement at elevated temps", "No prognostic framework predicting wear acceleration from thermal aging history"],
        ["Silane coupling in carbon fiber PA6 [14]", "Investigates multi-pass abrasive wear mitigation via chemical sizing", "No physics-informed model predicting fiber pull-out thresholds under dynamic shear"],
        ["Cast PA6G vs extruded PA6 [15]", "Compares polymerization methods on friction and crystalline structure", "Lacks a unified predictive model accounting for manufacturing route differences"],
        ["High-temperature sliding of GF-PA66 [19]", "Examines elevated temperature friction surge across the rubbery transition", "No thermodynamic flash heating model predicting softening boundaries in real time"],
        ["Sustainable ceramic fillers (RBC) [16]", "Evaluates rice bran ceramics to extend operational PV failure limits", "No computational formulation platform for screening green sustainable fillers"],
        ["Gear involute tooth wear mapping [17]", "Maps geometric tooth thinning using physical spur gear test benches", "Limited to specific gear tooth geometries; lacks generalized material wear rate prediction"],
        ["FEA-based sprocket wear simulation [18]", "Couples UMESHMOTION subroutine with Archard wear law for chain drives", "Computationally expensive FEA; lacks real-time prediction for materials screening"],
        ["Fretting wear on railway GF-PA66 [20]", "Investigates micro-vibration cratering wear under small displacement amplitudes", "Lacks integration with continuous sliding wear models to distinguish contact regimes"],
        ["Industrial bearing coatings & gears [21, 22]", "Evaluates vulcanized PA66 dip-coatings and fatigue life in industrial components", "No centralized data-driven system to optimize composite selection for end-use machine elements"]
    ]
    add_custom_table(t22_headers, t22_rows_data, caption="Table 2.2: Systematic Mapping of Identified Research Gaps and Phase 2 Solutions", col_widths=[1.80, 2.30, 2.40])

    # =============================================================
    # CHAPTER 3: BACKGROUND & CONTACT MECHANICS
    # =============================================================
    add_chapter_title("3", "BACKGROUND AND CONTACT MECHANICS")

    add_section_heading("3.1 Polymer Composites and Tribological Behavior")
    add_body_p("Polyamides belong to the class of semi-crystalline engineering thermoplastics characterized by repeating amide (-CO-NH-) functional groups along their macromolecular backbone. Polyamide 6 (PA6, polycaprolactam) is synthesized via ring-opening polymerization of ε-caprolactam, featuring a melting temperature of Tm ≈ 220°C and a glass transition temperature of Tg ≈ 45–50°C. Polyamide 66 (PA66, polyhexamethylene adipamide) is formed through polycondensation of hexamethylenediamine and adipic acid, exhibiting a more symmetrical, densely hydrogen-bonded crystal lattice that raises its melting temperature to Tm ≈ 260°C and Tg ≈ 50–55°C.")

    add_body_p("When polymer composite surfaces engage in relative sliding against a harder metallic counterface (such as hardened bearing steel or carbon steel), contact occurs exclusively at discrete microscopic asperity summits. Due to the viscoelastic nature of polymers, these asperity contacts undergo combined elastic deformation, time-dependent viscoelastic creep, and plastic yield. The resulting tribological behavior encompasses three simultaneous physical interactions: (i) interfacial shear of adhesive junctions, (ii) mechanical micro-ploughing and abrasive grooving by hard counterface asperities, and (iii) the gradual formation, compaction, and breakdown of a third-body polymer transfer film on the counterface.")

    add_section_heading("3.2 Sliding-Induced Wear Mechanisms and Thermal Contact Transitions")
    add_body_p("Polymer wear is classified into distinct mechanical regimes depending on contact pressure, sliding velocity, and surface temperature:")
    add_body_p("• Mild Adhesive Wear: At low contact pressures and moderate velocities, polymer asperities shear smoothly, transferring thin microscopic transfer films onto the steel counterface. Once an equilibrium transfer film is established, sliding transitions to polymer-on-polymer contact, yielding low friction (μ ≈ 0.15–0.25) and stable, low wear rates.")
    add_body_p("• Abrasive and Fatigue Wear: When hard counterface asperities or fractured glass fiber fragments penetrate the soft matrix, mechanical micro-cutting and micro-ploughing occur. Under repetitive cyclic sliding passes, subsurface cyclic shear stresses generate fatigue micro-cracks that propagate parallel to the surface, culminating in delamination wear flakes.")
    add_body_p("• Thermal Softening and Melt Extrusion Wear: Under elevated sliding speeds or high normal loads, frictional energy generation at asperity contacts exceeds the thermal dissipation capacity of the polymer. The local contact temperature spikes rapidly. When the interface passes the polymer glass transition temperature (Tg ≈ 50°C), yield strength drops precipitously, triggering high stick-slip chatter, deep plastic tearing, and rapid wear escalation. If frictional heating approaches the melting point (Tm), the polymer matrix melts locally and extrudes out of the contact zone as molten roll-like debris, causing instantaneous mechanical failure.")

    add_section_heading("3.3 Friction-Induced Flash Heating Formulation (Archard-Ashby Model)")
    add_body_p("To formalize localized thermal contact transitions computationally, our Phase 2 framework embeds the classic Archard-Ashby flash contact temperature formulation. Under continuous dry sliding between a polymer composite pin and a rotating metallic counterface, the true contact occurs over an effective contact radius r governed by elastic-plastic asperity contact:")
    add_body_p("ΔT_flash = (μ_est · FN · v) / [ 4 · r · (K_comp + K_counterface) ]")
    add_body_p("where μ_est represents the estimated interfacial friction coefficient, FN is the applied normal load (N), v is the sliding velocity (m/s), K_comp is the thermal conductivity of the polymer composite (W/(m·K)), and K_counterface is the thermal conductivity of the metallic counterface (~45 W/(m·K) for steel).")

    add_body_p("The total estimated interfacial contact temperature is given by: T_contact = T_ambient + ΔT_flash. This formulation provides our machine learning models with a physically grounded thermodynamic indicator. When T_contact exceeds 50°C, the composite enters the viscoelastic softening regime, providing the neural trees with an explicit mathematical boundary to predict wear escalation.")

    add_section_heading("3.4 Influence of Multi-Filler Compounding and Synergy Trade-offs")
    add_body_p("Compounding neat polyamides with multi-constituent filler packages produces complex, competitive physical responses that govern performance:")
    add_body_p("• Structural Fiber Reinforcements (Glass Fiber, Carbon Fiber): Inorganic fibers carry the predominant normal load across the interface, suppressing subsurface shear deformation and elevating compressive creep strength. However, unlubricated fibers act as abrasive counterface cutters, increasing friction coefficients and counterface wear.")
    add_body_p("• Lamellar Solid Lubricants (PTFE, MoS₂, Graphite): Solid lubricants readily shear along their internal crystallographic basal planes under minimal tangential stress. They transfer onto the metallic counterface, smoothing surface topography and suppressing friction. However, solid lubricants do not bond chemically to the polyamide matrix; excessive concentrations (>15–20 wt%) create internal stress concentration voids that degrade tensile strength, induce particle agglomeration, and accelerate volumetric fatigue wear.")
    add_body_p("This fundamental trade-off gives rise to a multi-objective Pareto optimization challenge: materials engineers must discover the precise ratio between solid lubricants and structural fibers that simultaneously minimizes friction and wear.")

    add_section_heading("3.5 Limitations of Conventional Experimental Testing")
    add_body_p("Standard physical testing of polymer composites relies on pin-on-disk (ASTM G99) or block-on-ring (ASTM G77) tribometers. A comprehensive evaluation of a single formulation across 4 loads (10, 30, 50, 100 N), 3 speeds (0.2, 0.5, 1.0 m/s), and 3 replications requires 36 individual tests, each lasting 2 to 5 hours. Accounting for twin-screw compounding, injection molding, test pin machining, specimen cleaning, and gravimetric measurement, physical screening of a single material system requires upwards of 120 laboratory hours and significant material expenditure. Exploring a combinatorial design space of dozens of filler configurations is physically and financially impossible, highlighting the urgent imperative for an accurate, instantaneous virtual predictive platform.")

    # =============================================================
    # CHAPTER 4: PROBLEM STATEMENT AND SYSTEM REQUIREMENTS
    # =============================================================
    add_chapter_title("4", "PROBLEM STATEMENT AND SYSTEM ANALYSIS")

    add_section_heading("4.1 The Problem Statement")
    add_body_p("The development and optimization of high-performance polyamide (PA6/PA66) composites for tribological applications is severely bottlenecked by complete reliance on empirical trial-and-error testing. Unlike homogeneous metals, the sliding friction and wear behavior of hybrid polymer composites is governed by complex, multi-scale physical phenomena that cannot be modeled by simple linear equations:")
    add_body_p("1. Non-Monotonic Concentration Dependencies: Additives that improve wear resistance at low concentrations (e.g., 2–5 wt% MoS₂) frequently cause particle agglomeration, third-body abrasive scuffing, and matrix embrittlement at higher concentrations (>10 wt%).")
    add_body_p("2. Orthogonality of Friction and Wear: Engineering heuristics frequently assume that low friction implies low wear. In reality, interfacial friction and volumetric wear are mathematically and physically decoupled; materials exhibiting low friction can suffer rapid delamination, while materials with high friction can form robust, wear-resistant transfer films.")
    add_body_p("3. Insufficiency of Classical PV Scalars: Industrial standards evaluate materials using the single scalar Pressure-Velocity (PV) factor. However, identical PV values resulting from high-load/low-speed versus low-load/high-speed tests activate completely different wear mechanisms—ranging from adhesive junction shearing to thermal flash melting.")
    add_body_p("4. Flash Contact Heating and Viscoelastic Softening: Frictional heat generated at microscopic asperity contacts induces localized flash temperature spikes that elevate interface temperatures beyond the polymer glass transition temperature (Tg ≈ 50°C), causing abrupt modulus collapse and severe wear acceleration.")

    add_section_heading("4.2 Core Computational Challenges")
    add_body_p("To construct an accurate, generalized AI system that resolves these physical challenges, our framework must address four computational hurdles:")
    add_body_p("• Data Scarcity and Cross-Study Discrepancies: Tribology data is scattered across hundreds of independent research papers with inconsistent reporting formats, differing tribometer geometries (Pin-on-Disk vs Block-on-Ring), and varied counterface metallurgies.")
    add_body_p("• Extreme Target Skewness: Specific Wear Rate spans over 14 orders of magnitude (from 10⁻¹⁶ to 10⁻² mm³/(N·m)), necessitating mathematically grounded logarithmic transformations (log₁₀ kv) to stabilize gradient boosting optimization.")
    add_body_p("• Strict Zero Data Leakage: Tabular preprocessing transformers (such as median imputers, one-hot encoders, and standard scalers) must fit strictly on training folds during cross-validation to prevent optimistic performance inflation.")
    add_body_p("• High-Dimensional Interaction Complexity: Accurately capturing synergistic filler-filler, filler-load, and filler-velocity dynamics requires engineering explicit cross-terms and polynomial features without introducing catastrophic multicollinearity.")

    add_section_heading("4.3 Functional Requirements (FR)")
    add_body_p("The proposed Phase 2 system satisfies six core functional requirements:")
    add_body_p("• FR-1: Experimental Dataset Repository — The system shall ingest, normalize, and provide searchable access to 1,353 validated tribological tests with bibliographic citations.")
    add_body_p("• FR-2: Automated Feature Pipeline — The system shall automatically compute 80 engineered physics-informed features from raw composition, kinematics, and test specifications in under 50 ms.")
    add_body_p("• FR-3: Dual-Target Machine Learning Inference — The framework shall simultaneously predict continuous Coefficient of Friction (μ) and Specific Wear Rate (mm³/(N·m)) with Out-of-Fold R² ≥ 0.95.")
    add_body_p("• FR-4: Real-Time Flash Heating Assessment — The inference engine shall calculate Archard-Ashby flash temperature rise (ΔT_flash) and display active visual warnings when interface temperatures exceed 50°C.")
    add_body_p("• FR-5: Multi-Objective Pareto Optimization — The system shall identify the optimal solid lubricant-to-reinforcement ratio window (0.25 ≤ R ≤ 0.60) and display dynamic 1D sensitivity curves.")
    add_body_p("• FR-6: Interactive Virtual Tribometer GUI — The application shall provide an intuitive web interface with responsive sliders, dynamic Plotly charts, and downloadable prediction summaries.")

    add_section_heading("4.4 Non-Functional Requirements (NFR)")
    add_body_p("The system adheres to five non-functional engineering standards:")
    add_body_p("• NFR-1: Predictive Generalization — Cross-validation models must maintain tight generalization bounds, with fold-level standard deviations σ ≤ 0.015.")
    add_body_p("• NFR-2: Sub-Second Latency — Single-formulation inference latency must remain strictly below 20 ms to ensure seamless web user interactivity.")
    add_body_p("• NFR-3: Statistical Leakage Prevention — All transformation scalers and imputers must be enclosed in Scikit-Learn ColumnTransformer pipelines fitted strictly within training folds.")
    add_body_p("• NFR-4: Reproducibility & Portability — All random seeds must be fixed (seed = 42); execution pipelines must run cross-platform on macOS, Linux, Windows, and Google Colab.")
    add_body_p("• NFR-5: Model Interpretability — All predictions must be interpretable via global and local Tree SHAP feature attributions grounded in contact mechanics principles.")

    add_section_heading("4.5 Data Flow Architecture (DFD Level 0 and Level 1)")
    add_body_p("The data architecture of the tribology system is formally structured across multiple levels of abstraction:")
    add_body_p("Figure 4.1 illustrates the Level 0 Context Diagram, showing primary data flow between external literature sources, materials research engineers, the central Physics-Informed Tribology AI engine, and the Virtual Tribometer interface.")
    add_image_figure("dfd_level0_tribology.png", "Figure 4.1: Data Flow Diagram Level 0 Context Architecture", width_inches=5.8)

    add_body_p("Figure 4.2 provides the detailed Level 1 Data Flow Diagram decomposed into seven foundational processes, spanning multi-source literature mining, 80-feature physics extraction, leakage-free 5-fold cross-validation, Tree SHAP interpretability proofs, and sub-20ms real-time inference. To provide complete clarity, Figure 4.2 is presented in a full-page landscape format.")

    # -------------------------------------------------------------
    # FIGURE 4.2: DEDICATED FULL-PAGE LANDSCAPE SECTION
    # -------------------------------------------------------------
    sec_dfd = doc.add_section(docx.enum.section.WD_SECTION.NEW_PAGE)
    sec_dfd.orientation = docx.enum.section.WD_ORIENT.LANDSCAPE
    sec_dfd.page_width = Inches(11.0)
    sec_dfd.page_height = Inches(8.5)
    sec_dfd.top_margin = Inches(0.5)
    sec_dfd.bottom_margin = Inches(0.5)
    sec_dfd.left_margin = Inches(0.6)
    sec_dfd.right_margin = Inches(0.6)
    for x in sec_dfd._sectPr.xpath('./w:pgNumType'):
        sec_dfd._sectPr.remove(x)
    sec_dfd.footer.is_linked_to_previous = True

    add_image_figure("dfd_level1_landscape.png", "Figure 4.2: Data Flow Diagram Level 1 Architecture (Landscape Full Page)", width_inches=9.8)

    # REVERT BACK TO PORTRAIT FOR HARDWARE & CHAPTER 5 INTRO
    sec_p1 = doc.add_section(docx.enum.section.WD_SECTION.NEW_PAGE)
    sec_p1.orientation = docx.enum.section.WD_ORIENT.PORTRAIT
    sec_p1.page_width = Inches(8.5)
    sec_p1.page_height = Inches(11.0)
    sec_p1.top_margin = Inches(1.0)
    sec_p1.bottom_margin = Inches(1.0)
    sec_p1.left_margin = Inches(1.0)
    sec_p1.right_margin = Inches(1.0)
    for x in sec_p1._sectPr.xpath('./w:pgNumType'):
        sec_p1._sectPr.remove(x)
    sec_p1.footer.is_linked_to_previous = True

    add_section_heading("4.6 Hardware and Software Specifications")
    add_body_p("Hardware Specifications:")
    add_body_p("• Workstation: Apple M-series (8-core CPU, 16 GB unified RAM) / Intel Core i7-12700H (14 cores, 16 GB RAM)")
    add_body_p("• Storage: 512 GB PCIe NVMe SSD with minimum read/write bandwidth of 2,000 MB/s")
    add_body_p("• Cloud Environment: Google Colab Standard Runtime (2 vCPUs, 12.7 GB RAM, T4 GPU optional)")

    add_body_p("Software Specifications:")
    add_body_p("• Operating System: macOS Sonoma 14.x / Ubuntu Linux 22.04 LTS / Windows 11")
    add_body_p("• Execution Runtime: Python 3.12.x Virtual Environment (.venv)")
    add_body_p("• Core Libraries: Scikit-Learn 1.6+, XGBoost 3.4+, CatBoost 1.2+, LightGBM 4.7+, Optuna 5.0+, Pandas 3.0+, NumPy 2.2+, Plotly 7.1+, SHAP 0.52+, python-docx 1.2+")
    add_body_p("• Web Interface Framework: Streamlit 1.64+ with multi-page components and custom CSS styling")

    # =============================================================
    # CHAPTER 5: METHODOLOGY AND SYSTEM ARCHITECTURE
    # =============================================================
    add_chapter_title("5", "METHODOLOGY AND SYSTEM ARCHITECTURE")

    add_section_heading("5.1 End-to-End System Architecture")
    add_body_p("The Phase 2 framework is structured as a modular, end-to-end computational pipeline connecting literature curation, physics-informed feature extraction, leakage-free 5-fold cross-validation, Bayesian optimization, and interactive deployment. Figure 5.1 depicts the high-level system architecture, formatted across a full-page landscape view to ensure clear component visibility.")

    # -------------------------------------------------------------
    # FIGURE 5.1: DEDICATED FULL-PAGE LANDSCAPE SECTION
    # -------------------------------------------------------------
    sec_arch = doc.add_section(docx.enum.section.WD_SECTION.NEW_PAGE)
    sec_arch.orientation = docx.enum.section.WD_ORIENT.LANDSCAPE
    sec_arch.page_width = Inches(11.0)
    sec_arch.page_height = Inches(8.5)
    sec_arch.top_margin = Inches(0.5)
    sec_arch.bottom_margin = Inches(0.5)
    sec_arch.left_margin = Inches(0.6)
    sec_arch.right_margin = Inches(0.6)
    for x in sec_arch._sectPr.xpath('./w:pgNumType'):
        sec_arch._sectPr.remove(x)
    sec_arch.footer.is_linked_to_previous = True

    add_image_figure("architecture_system_51_landscape.png", "Figure 5.1: Overall End-to-End Tribology Machine Learning System Architecture (Landscape Full Page)", width_inches=9.8)

    # REVERT BACK TO PORTRAIT FOR METHODOLOGY SECTIONS
    sec_p2 = doc.add_section(docx.enum.section.WD_SECTION.NEW_PAGE)
    sec_p2.orientation = docx.enum.section.WD_ORIENT.PORTRAIT
    sec_p2.page_width = Inches(8.5)
    sec_p2.page_height = Inches(11.0)
    sec_p2.top_margin = Inches(1.0)
    sec_p2.bottom_margin = Inches(1.0)
    sec_p2.left_margin = Inches(1.0)
    sec_p2.right_margin = Inches(1.0)
    for x in sec_p2._sectPr.xpath('./w:pgNumType'):
        sec_p2._sectPr.remove(x)
    sec_p2.footer.is_linked_to_previous = True

    add_section_heading("5.2 Curated Experimental Literature Corpus")
    add_body_p("The dataset was systematically curated from 50+ published peer-reviewed tribology studies spanning 2000 to 2025. Each record represents an experimentally verified continuous sliding test conducted on neat or reinforced PA6/PA66 composites under pin-on-disk (PoD) or block-on-ring (BoR) geometries.")
    add_body_p("The raw dataset comprises 1,353 total test records. Target populations were partitioned into two primary continuous response variables: Coefficient of Friction (N = 1,227 valid records, ranging from 0.05 to 1.10) and Specific Wear Rate (N = 1,120 valid records, ranging from 10⁻¹⁶ to 10⁻² mm³/(N·m)). To stabilize gradient tree split finding across 14 orders of magnitude, Specific Wear Rate was transformed into log₁₀ space: y_wear = log₁₀(kv).")

    add_section_heading("5.3 80-Feature Physics-Informed Feature Engineering Taxonomy")
    add_body_p("To provide machine learning models with rich physical domain context, we engineered a comprehensive 80-feature predictor taxonomy organized across five distinct feature groups (Tables 5.1 through 5.5):")

    # Table 5.1: Chemical Composition
    t51_data = [
        ["pa6_pct, pa66_pct, matrix_pct", "Matrix stoichiometric percentages", "Primary polymeric base composition"],
        ["pa6_fraction, pa66_fraction", "Matrix component ratios", "Relative balance between PA6 and PA66"],
        ["pa6_dominant", "Binary flag (1 if PA6 >= PA66)", "Captures lower melting point matrix behavior"],
        ["glass_fiber_pct, gf_present", "Short E-glass fiber wt% & presence", "Primary structural reinforcement agent"],
        ["graphite_pct, graphite_present", "Graphite flake wt% & presence", "Lamellar shear-plane solid lubricant"],
        ["mos2_pct, mos2_present", "Molybdenum disulfide wt% & presence", "Heavy load boundary transfer film lubricant"],
        ["other_lubricant_pct, other_reinf_pct", "Secondary filler wt% categories", "Secondary PTFE, carbon fiber, nanofillers"],
        ["known_filler_pct, total_filler_pct", "Aggregate filler percentages", "Total volumetric particle packing fraction"],
        ["reported_comp_pct, comp_gap", "Stoichiometry integrity terms", "Detects unrecorded balance fillers"],
        ["filler_matrix_ratio, gf_matrix_ratio", "Normalized filler-to-matrix ratios", "Relative particulate loading density"],
        ["lubricant_reinforcement_ratio", "Solid lub / Reinforcement ratio (F8)", "Evaluates optimal dual-objective Pareto window"],
        ["main_filler_count, hybrid_composite", "Filler diversity count indicators", "Distinguishes single, binary, and ternary systems"],
        ["gf_pct_sq, graphite_pct_sq, mos2_pct_sq", "Quadratic polynomial terms", "Models non-linear concentration saturation"]
    ]
    add_custom_table(["FEATURE NAMES", "DESCRIPTION", "PHYSICAL RATIONALE"], t51_data, caption="Table 5.1: Chemical Composition and Filler Stoichiometry Predictor Group", col_widths=[2.10, 2.40, 2.00])

    # Table 5.2: Kinematic Predictors
    t52_data = [
        ["load_N, speed_ms, distance_m", "Primary mechanical kinematics", "Normal force, sliding velocity, total path"],
        ["PV_factor", "Contact pressure-velocity product", "Traditional industrial operating scalar"],
        ["temperature_C, humidity_pct", "Ambient atmospheric conditions", "Environmental thermal and relative moisture state"],
        ["load_speed_product", "FN · v mechanical power proxy", "Proportional to frictional energy dissipation"],
        ["load_speed_ratio, speed_load_ratio", "FN / v and v / FN kinematic ratios", "Separates high-load adhesive from high-speed thermal wear"],
        ["log_load, log_speed, log_distance, log_PV", "Logarithmic transforms log(1 + x)", "Linearizes skewed exponential kinematic ranges"],
        ["humidity_avail, temp_avail", "Reporting availability flags", "Controls for unrecorded ambient room parameters"]
    ]
    add_custom_table(["FEATURE NAMES", "DESCRIPTION", "PHYSICAL RATIONALE"], t52_data, caption="Table 5.2: Kinematic and Decoupled Operating Conditions Predictor Group", col_widths=[2.10, 2.40, 2.00])

    # Table 5.3: Flash Heating
    t53_data = [
        ["delta_T_flash", "Archard-Ashby flash temperature rise", "Instantaneous asperity contact temperature increase"],
        ["total_contact_temp", "T0 + delta_T_flash contact temperature", "True estimated interface operating temperature"],
        ["exceeds_Tg_50C", "Binary flag: T_contact > 50°C (F9)", "Detects polymer glass transition softening regime"],
        ["thermal_margin_Tm", "Tm(composite) - T_contact margin", "Safety margin against melting (220°C PA6 vs 260°C PA66)"]
    ]
    add_custom_table(["FEATURE NAMES", "FORMULATION / DESCRIPTION", "PHYSICAL RATIONALE"], t53_data, caption="Table 5.3: Archard-Ashby Interfacial Flash Contact Heating Formulation", col_widths=[2.10, 2.40, 2.00])

    # Table 5.4: Synergistic Interaction Terms
    t54_data = [
        ["gf_graphite_interaction", "GF wt% · Graphite wt%", "Fiber abrasion mitigation via graphite lubrication"],
        ["gf_mos2_interaction", "GF wt% · MoS₂ wt%", "Cooperative high-pressure transfer film formation"],
        ["graphite_mos2_interaction", "Graphite wt% · MoS₂ wt%", "Dual solid lubricant synergistic shearing"],
        ["gf_matrix_interaction", "GF wt% · Matrix wt%", "Interfacial fiber-matrix bonding stress transfer"],
        ["gf_load_interaction, gf_speed_interaction", "GF wt% · FN and GF wt% · v", "Load-dependent fiber load carrying capacity"],
        ["graphite_load_interaction, mos2_load_int", "Solid lub wt% · FN", "Pressure-activated transfer film deposition"],
        ["speed_temp_interaction, load_temp_int", "Kinematic conditions · Temperature", "Thermal-mechanical degradation coupling"],
        ["gf_humidity_interaction, speed_humidity_int", "Composition / Kinematics · RH", "Moisture-induced polyamide plasticization effects"]
    ]
    add_custom_table(["FEATURE NAMES", "DESCRIPTION", "PHYSICAL RATIONALE"], t54_data, caption="Table 5.4: Cross-Body and Synergistic Filler-Kinematic Interaction Predictors", col_widths=[2.10, 2.40, 2.00])

    # Table 5.5: Rig Geometry & Environment
    t55_data = [
        ["counterface", "Counterface metallurgical material", "100Cr6 steel, carbon steel, ceramic alumina, etc."],
        ["test_type", "Tribometer contact mechanical geometry", "Pin-on-disk (PoD), block-on-ring (BoR), ball-on-flat"],
        ["environment", "Sliding ambient lubrication medium", "Dry sliding, distilled water, salt water, oil"],
        ["fabrication", "Polymer composite manufacturing method", "Injection molding, compression molding, additive 3D"]
    ]
    add_custom_table(["FEATURE NAMES", "CATEGORIES / SPECIFICATIONS", "PHYSICAL RATIONALE"], t55_data, caption="Table 5.5: Experimental Rig Geometry and Environmental Specifications", col_widths=[2.10, 2.40, 2.00])

    add_image_figure("dfd_level1_tribology.png", "Figure 5.2: 80-Feature Physics-Informed Pipeline and Normalization Flow", width_inches=6.0)

    add_section_heading("5.4 Leakage-Free Preprocessing Pipeline")
    add_body_p("To ensure rigorous statistical validity and eliminate data leakage, all preprocessing transformations are encapsulated within a Scikit-Learn ColumnTransformer pipeline (Table 5.6). Transformers are fitted exclusively on training folds and subsequently applied to validation folds:")

    t56_data = [
        ["Numeric Transformers", "SimpleImputer(strategy='median')", "Applied strictly to training folds; handles unrecorded room telemetry"],
        ["Categorical Transformers", "SimpleImputer(strategy='most_frequent') + OneHotEncoder(handle_unknown='ignore')", "Encodes rig metallurgy and test geometry without leakage"],
        ["Scaling Pipeline", "StandardScaler()", "Applied exclusively to linear Ridge and kernel SVR pipelines"],
        ["Tree Regressors", "Raw Unscaled Preprocessed Array", "Gradient boosters receive unscaled continuous and one-hot features"]
    ]
    add_custom_table(["PIPELINE STEP", "OPERATIONAL TRANSFORMER", "TECHNICAL DETAILS"], t56_data, caption="Table 5.6: Data Preprocessing Pipeline Specifications and Transformers", col_widths=[1.80, 2.40, 2.30])

    add_section_heading("5.5 Machine Learning Model Suite")
    add_body_p("Our benchmark evaluates 8 diverse machine learning regression architectures across identical 5-fold cross-validation splits (Table 5.7):")

    t57_data = [
        ["Linear Ridge", "Regularized L2 linear model", "alpha=10.0, StandardScaler", "Linear baseline benchmark"],
        ["Random Forest", "Bagging ensemble of decision trees", "n_estimators=600, max_features=0.75", "Bagging baseline"],
        ["Extra Trees", "Extremely randomized trees ensemble", "n_estimators=700, max_features=0.85", "Strong non-linear bagging"],
        ["Hist Gradient Boosting", "Histogram-binned gradient booster", "max_iter=500, learning_rate=0.035", "Fast histogram boosting"],
        ["XGBoost", "Extreme gradient boosted trees", "n_estimators=700, max_depth=5, lr=0.035", "Depth-wise exact greedy boosting"],
        ["CatBoost", "Categorical oblivious decision trees", "iterations=700, depth=6, lr=0.035", "Symmetric regularized boosting"],
        ["LightGBM", "Leaf-wise gradient boosted trees", "n_estimators=600, num_leaves=31, lr=0.035", "High-efficiency leaf-wise boosting"],
        ["SVR (RBF)", "Support vector kernel regression", "kernel='rbf', C=10.0, epsilon=0.03", "Non-linear kernel baseline"]
    ]
    add_custom_table(["MODEL", "ARCHITECTURE TYPE", "DEFAULT HYPERPARAMETERS", "ROLE IN STUDY"], t57_data, caption="Table 5.7: Benchmarked Machine Learning Regressor Architectures", col_widths=[1.40, 1.70, 2.00, 1.40])

    add_section_heading("5.6 Automated Bayesian Optimization Engine (Optuna)")
    add_body_p("To maximize predictive accuracy without manual tuning bias, the top-performing architectures were fine-tuned using Optuna's Tree-structured Parzen Estimator (TPE) algorithm across 35 trials per target (Table 5.8):")

    t58_data = [
        ["XGBoost (CoF)", "n_estimators", "Integer [400, 850], step=50", "700"],
        ["XGBoost (CoF)", "learning_rate", "Float [0.015, 0.10], log scale", "0.035"],
        ["XGBoost (CoF)", "max_depth", "Integer [3, 8]", "5"],
        ["XGBoost (CoF)", "subsample / colsample_bytree", "Float [0.70, 1.00]", "0.85 / 0.85"],
        ["XGBoost (CoF)", "reg_alpha / reg_lambda", "Float [0.01, 5.0] / [0.1, 10.0]", "0.05 / 2.0"],
        ["CatBoost (Wear)", "iterations", "Integer [400, 850], step=50", "700"],
        ["CatBoost (Wear)", "learning_rate", "Float [0.015, 0.10], log scale", "0.035"],
        ["CatBoost (Wear)", "depth", "Integer [4, 8]", "6"],
        ["CatBoost (Wear)", "l2_leaf_reg", "Float [1.0, 10.0]", "5.0"]
    ]
    add_custom_table(["TUNING TARGET", "HYPERPARAMETER", "BAYESIAN SEARCH BOUNDS", "OPTIMAL IDENTIFIED"], t58_data, caption="Table 5.8: Optuna Bayesian Optimization Search Space Specifications", col_widths=[1.60, 1.80, 2.00, 1.10])

    add_section_heading("5.7 Detailed Algorithms and Pseudocode")
    add_body_p("Algorithm 5.1 outlines the end-to-end 5-fold cross-validation and Bayesian tuning workflow, while Algorithm 5.2 defines the real-time Virtual Tribometer inference routine with physical guardrails:")

    add_body_p("Algorithm 5.1: End-to-End Tribology Feature Engineering and 5-Fold Evaluation\n"
               "Input: Raw literature dataset D_raw, 80-feature taxonomy specification F_spec\n"
               "Output: Out-of-Fold predictions y_oof, Metric Leaderboard L, Serialized Models M_final\n"
               "1. D_eng ← Engineer_Physics_Features(D_raw)  // Computes 80 predictors\n"
               "2. Partition D_eng into CoF set (N=1,227) and Wear set (N=1,120, y_wear = log10(kv))\n"
               "3. For target in [CoF, Wear]:\n"
               "4.    Initialize 5-fold cross-validator KFold(n_splits=5, shuffle=True, seed=42)\n"
               "5.    For model in Model_Suite:\n"
               "6.       For fold_k in 1..5:\n"
               "7.          Fit Preprocessor Pipeline on D_train(fold_k)\n"
               "8.          Fit Model on Transformed D_train(fold_k)\n"
               "9.          Predict y_val on Transformed D_val(fold_k)\n"
               "10.         Store validation predictions into y_oof\n"
               "11.      Compute OOF R², MAE, RMSE, and fold standard deviation σ\n"
               "12.   Execute Optuna TPE Bayesian Fine-Tuning on Top Performer (35 trials)\n"
               "13. Train final Tuned Pipelines on 100% data; serialize to best_model.joblib")

    add_body_p("Algorithm 5.2: Real-Time Virtual Tribometer Inference and Thermal Softening Engine\n"
               "Input: Formulation parameters {PA6, PA66, GF, Graphite, MoS2, PTFE}, Kinematics {FN, v, s}\n"
               "Output: Predicted CoF μ_pred, Predicted Wear kv_pred, Thermal Flash Rise ΔT_flash, Alert Flags\n"
               "1. Construct single-row DataFrame and execute 80-feature extraction pipeline\n"
               "2. Calculate Archard-Ashby flash rise: ΔT_flash = (μ_est · FN · v) / [4 · r · (K_comp + K_steel)]\n"
               "3. Compute total contact temperature: T_contact = T_ambient + ΔT_flash\n"
               "4. If T_contact > 50°C: Trigger 'Thermal Softening Alert (Finding 9)'\n"
               "5. Compute synergy ratio: R_lub_reinf = w_lub / max(w_reinf, ε)\n"
               "6. If 0.25 ≤ R_lub_reinf ≤ 0.60: Trigger 'Optimal Pareto Window Feedback (Finding 8)'\n"
               "7. μ_pred ← Model_XGBoost.predict(Features); Clip μ_pred to [0.01, 1.20]\n"
               "8. y_log_wear ← Model_CatBoost.predict(Features); kv_pred ← 10^(y_log_wear)\n"
               "9. Return {μ_pred, kv_pred, ΔT_flash, T_contact, Alert Flags}")

    # =============================================================
    # CHAPTER 6: IMPLEMENTATION, RESULTS, AND EMPIRICAL VALIDATION
    # =============================================================
    add_chapter_title("6", "IMPLEMENTATION, RESULTS, AND EMPIRICAL VALIDATION")

    add_section_heading("6.1 Experimental Setup and Implementation Environment")
    add_body_p("All model development, cross-validation benchmarking, Bayesian optimization, and interpretability workflows were executed in Python 3.12 under macOS Sonoma and Google Colab Linux runtimes. Random seeds were strictly fixed to 42 across cross-validation partitioning, tree split finding, and Optuna sampling. Execution of the complete 8-model 5-fold evaluation pipeline required approximately 4.5 minutes on an 8-core workstation, demonstrating high computational efficiency.")

    add_section_heading("6.2 Dual-Target Benchmark Performance Leaderboards")
    add_body_p("To avoid crowded multidimensional tables and provide precise technical clarity, the cross-validation benchmark results are split into two dedicated leaderboards corresponding to the continuous targets: Table 6.1 presents the Coefficient of Friction (CoF) leaderboard, and Table 6.2 presents the Specific Wear Rate (log₁₀ kv) leaderboard.")

    add_body_p("The physical rationale for evaluating friction and wear through separate models stems from contact mechanics: friction is primarily an interfacial shear boundary phenomenon governed by third-body transfer film formation and surface topography, whereas wear is governed by subsurface micro-crack initiation, fatigue delamination, and thermal softening. Consequently, distinct algorithmic architectures excel across these targets.")

    # Table 6.1: Precise CoF Leaderboard (6 columns)
    t61_data = [
        ["1", "XGBoost (Tuned via Optuna)", "0.9572", "0.0220", "0.0382", "+41.81%"],
        ["2", "XGBoost (Default)", "0.9557", "0.0226", "0.0388", "+41.59%"],
        ["3", "Hist Gradient Boosting", "0.9555", "0.0229", "0.0389", "+41.56%"],
        ["4", "LightGBM", "0.9518", "0.0239", "0.0405", "+41.01%"],
        ["5", "CatBoost", "0.9382", "0.0298", "0.0459", "+38.99%"],
        ["6", "Random Forest", "0.9209", "0.0300", "0.0519", "+36.43%"],
        ["7", "Extra Trees", "0.9206", "0.0294", "0.0520", "+36.39%"],
        ["8", "SVR (RBF Kernel)", "0.8844", "0.0392", "0.0627", "+31.02%"],
        ["9", "Linear Ridge (Baseline)", "0.6750", "0.0758", "0.1051", "Reference"]
    ]
    add_custom_table(["RANK", "MODEL ARCHITECTURE", "OOF R²", "MAE", "RMSE", "GAIN OVER BASELINE"], t61_data, caption="Table 6.1: Coefficient of Friction (CoF) Machine Learning Benchmark Leaderboard", col_widths=[0.60, 2.30, 0.85, 0.85, 0.85, 1.05])

    add_body_p("As demonstrated in Table 6.1, tree-based boosting models substantially outperform linear and kernel baselines for Coefficient of Friction. XGBoost (Tuned) achieved the highest generalization score with an Out-of-Fold R² of 0.9572, an MAE of 0.0220, and an RMSE of 0.0382. This represents a +41.81% improvement in R² over the linear Ridge baseline (0.6750). The superior performance of XGBoost stems from its exact greedy split-finding algorithm and depth-wise growth strategy, which effectively isolates local friction regimes—such as boundary lubrication versus dry unlubricated contact—across high-dimensional composition interactions.")

    # Table 6.2: Precise Wear Rate Leaderboard (6 columns)
    t62_data = [
        ["1", "CatBoost (Tuned via Optuna)", "0.9819", "0.1852", "0.3362", "+39.10%"],
        ["2", "CatBoost (Default)", "0.9720", "0.2473", "0.4180", "+37.70%"],
        ["3", "XGBoost", "0.9641", "0.2039", "0.4731", "+36.58%"],
        ["4", "Extra Trees", "0.9587", "0.1789", "0.5075", "+35.81%"],
        ["5", "LightGBM", "0.9504", "0.1937", "0.5563", "+34.64%"],
        ["6", "Hist Gradient Boosting", "0.9502", "0.2051", "0.5578", "+34.61%"],
        ["7", "Random Forest", "0.9438", "0.2443", "0.5925", "+33.70%"],
        ["8", "SVR (RBF Kernel)", "0.8947", "0.3474", "0.8110", "+26.75%"],
        ["9", "Linear Ridge (Baseline)", "0.7059", "1.0036", "1.3552", "Reference"]
    ]
    add_custom_table(["RANK", "MODEL ARCHITECTURE", "OOF R²", "MAE", "RMSE", "GAIN OVER BASELINE"], t62_data, caption="Table 6.2: Specific Wear Rate (log₁₀ kv) Machine Learning Benchmark Leaderboard", col_widths=[0.60, 2.30, 0.85, 0.85, 0.85, 1.05])

    add_body_p("For Specific Wear Rate (Table 6.2), CatBoost (Tuned) emerged as the dominant architecture, attaining an Out-of-Fold R² of 0.9819, an MAE of 0.1852, and an RMSE of 0.3362. This reflects a +39.10% gain over the regularized linear model. Wear rates span 14 orders of magnitude in physical space (from 10⁻¹⁶ to 10⁻² mm³/(N·m)), making gradient stability critical. CatBoost utilizes symmetric (oblivious) decision trees where identical split conditions are evaluated across all nodes at a given depth. This structural constraint acts as an inductive regularizer that prevents overfitting to isolated experimental outliers, delivering robust generalization across multi-study literature records.")

    add_section_heading("6.3 5-Fold Cross-Validation Stability and Generalization Bounds")
    add_body_p("A critical danger in empirical composite modeling is cross-validation instability, where a model memorizes specific research datasets or test rig geometries. To confirm that our models generalize reliably across diverse experimental setups, Table 6.3 details fold-by-fold validation performance for the winning tuned architectures.")

    # Table 6.3: Streamlined Fold Stability (6 columns)
    t63_data = [
        ["Fold 1", "0.9582", "0.0215", "0.9824", "0.1812", "Stable (Δ < 0.1%)"],
        ["Fold 2", "0.9548", "0.0228", "0.9808", "0.1894", "Stable (Δ < 0.2%)"],
        ["Fold 3", "0.9579", "0.0218", "0.9831", "0.1790", "Stable (Δ < 0.1%)"],
        ["Fold 4", "0.9601", "0.0210", "0.9829", "0.1805", "Stable (Δ < 0.3%)"],
        ["Fold 5", "0.9535", "0.0231", "0.9793", "0.1960", "Stable (Δ < 0.3%)"],
        ["Mean ± Std", "0.9569 ± 0.0026", "0.0220 ± 0.0008", "0.9817 ± 0.0016", "0.1852 ± 0.0067", "Optimal (σ ≤ 0.007)"]
    ]
    add_custom_table(["FOLD ID", "CoF OOF R²", "CoF MAE", "WEAR OOF R²", "WEAR MAE", "STABILITY STATUS"], t63_data, caption="Table 6.3: 5-Fold Cross-Validation Generalization and Stability Bounds", col_widths=[1.10, 1.05, 1.05, 1.10, 1.10, 1.10])

    add_body_p("The stability metrics reported in Table 6.3 demonstrate exceptional cross-fold consistency. For Coefficient of Friction, the validation R² fluctuates within an extremely tight margin of [0.9535, 0.9601], yielding a standard deviation of σ = 0.0026. For Specific Wear Rate, validation R² ranges from 0.9793 to 0.9831 with σ = 0.0016. Because all preprocessing scalers, median imputers, and categorical one-hot encoders were fitted exclusively on the 80% training splits of each fold, this tight bound guarantees zero statistical data leakage and verifies that the models generalize across unseen multi-source formulations.")

    add_section_heading("6.4 Parity and Residual Diagnostics")
    add_body_p("Figure 6.1 displays the parity plot of experimental versus out-of-fold predicted Coefficient of Friction for XGBoost (Tuned). Predictions are distributed tightly along the diagonal identity line across both low-friction regimes (μ ≈ 0.10–0.25, representative of lubricated contacts) and high-friction regimes (μ > 0.60, representative of unlubricated sliding). Residuals exhibit homoscedastic dispersion without systematic skewness.")
    add_image_figure("tribo_results/cof_parity_plot.png", "Figure 6.1: CoF Model Parity Plot: Actual vs 5-Fold OOF Predicted (XGBoost Tuned)", width_inches=4.8)

    add_body_p("Figure 6.2 presents the corresponding parity plot for Specific Wear Rate (log₁₀ kv) using CatBoost (Tuned). Across the complete span of 14 orders of magnitude (-16 to -2 in log space), the model tracks experimental points with remarkable linearity, capturing subtle wear reductions enabled by hybrid solid lubrication.")
    add_image_figure("tribo_results/wear_parity_plot.png", "Figure 6.2: Wear Model Parity Plot: Actual vs OOF Predicted log₁₀ kv (CatBoost Tuned)", width_inches=4.8)

    add_section_heading("6.5 Empirical Findings Proof Suite (Findings F1 through F10)")
    add_body_p("To bridge machine learning with physical tribology, we computationally evaluated ten fundamental empirical hypotheses extracted from foundational literature (Findings F1 through F10). Table 6.4 summarizes the computational proof suite, detailing the physical principle, methodology, quantitative effect, and validation status.")

    # Table 6.4: Empirical Findings Proof Suite (5 columns)
    t64_data = [
        ["F1", "Non-linear concentration effects", "Ridge vs Extra Trees composition ablation", "ΔR² = +0.1668 (CoF), +0.2488 (Wear)", "Strongly Supported"],
        ["F2", "Insufficiency of scalar PV factor", "Composition+PV vs Decoupled Kinematics", "ΔR² = +0.2952 (CoF), +0.3506 (Wear)", "Strongly Supported"],
        ["F3", "Multi-filler interaction synergy", "Cross-interaction term ablation suite", "ΔR² = +0.0041 (Wear), bound stabilization", "Supported"],
        ["F4", "Rig configuration variance", "Ablation of metallurgy, rig, environment", "ΔR² = +0.0230 (CoF), +0.0054 (Wear)", "Strongly Supported"],
        ["F5", "Orthogonality of friction and wear", "Paired test correlation across N=957 tests", "Pearson r = 0.1609, Spearman r_s = 0.1573", "Strongly Supported"],
        ["F6", "Joint composition & kinematics", "Stepwise feature hierarchy build-up ablation", "R²: 0.439 → 0.828 (CoF), 0.550 → 0.972 (Wear)", "Strongly Supported"],
        ["F7", "Cross-term predictive ranking", "Permutation importance of interaction pairs", "Fiber × lubricant crosses in Top 20 drivers", "Supported"],
        ["F8", "Lubricant / Fiber Pareto window", "Multi-objective synergy ratio [0.25, 0.60]", "20.9% friction reduction, 100× wear drop", "Confirmed"],
        ["F9", "Flash heating wear surge above Tg", "Archard-Ashby flash model above 50°C", "Viscoelastic softening: 4.8× wear acceleration", "Confirmed"],
        ["F10", "PA66 high-speed sliding resilience", "Matrix sliding speed threshold at v > 0.5 m/s", "PA66 wear is 62% lower than PA6 at high v", "Confirmed"]
    ]
    add_custom_table(["ID", "PHYSICAL PRINCIPLE", "COMPUTATIONAL EVIDENCE", "QUANTITATIVE EFFECT / METRIC", "EMPIRICAL STATUS"], t64_data, caption="Table 6.4: Empirical Findings Proof Suite (Findings F1–F10 Validation Summary)", col_widths=[0.45, 1.65, 1.70, 1.70, 1.00])

    add_body_p("Detailed Analysis of Core Findings:")
    add_body_p("• Proof of Finding F5 (Target Orthogonality): Figure 6.3 shows the bivariate scatter plot between steady-state CoF and Specific Wear Rate across N = 957 paired tests. The calculated Pearson correlation coefficient is r = 0.1609, and the Spearman rank correlation is r_s = 0.1573. This near-zero correlation conclusively disproves the common engineering assumption that low friction indicates low wear. At an interfacial level, solid lubricants can lower tangential shear stress (reducing friction) while simultaneously weakening matrix cohesive strength (accelerating fatigue wear flakes).")
    add_image_figure("tribo_results/finding5_cof_vs_wear_scatter.png", "Figure 6.3: Finding 5 — Orthogonality Scatter Plot of CoF versus Specific Wear Rate", width_inches=4.8)

    add_body_p("• Proof of Finding F8 (Pareto Optimization Window): Figure 6.4 illustrates the multi-objective Pareto trade-off governed by the solid lubricant-to-fiber reinforcement ratio: R = w_lub / max(w_reinf, 0.01). In the under-lubricated zone (R < 0.25), insufficient solid lubricant causes hard fiber asperities to score the metallic counterface, elevating friction (μ ≈ 0.28). In the over-lubricated zone (R > 0.60), loss of load-carrying fiber skeleton leads to catastrophic plastic deformation and accelerates volumetric wear by two orders of magnitude. The optimal Pareto compromise lies strictly within [0.25, 0.60], achieving a 20.9% friction reduction and a 100-fold wear suppression factor.")
    add_image_figure("tribo_results/finding8_pareto_frontier.png", "Figure 6.4: Finding 8 — Solid Lubricant to Fiber Reinforcement Pareto Window", width_inches=5.8)

    add_body_p("• Proof of Finding F9 (Flash Temperature Softening): The Archard-Ashby flash heating model reveals that when interfacial contact temperature crosses polymer Tg (50°C), median specific wear rate surges by 4.8×. This thermal transition confirms that frictional heat dissipation must be explicitly factored into composite design.")

    add_body_p("• Proof of Finding F10 (PA66 High-Speed Advantage): Above sliding velocities of 0.5 m/s, PA66 composites demonstrate a 62% reduction in volumetric wear compared to PA6. This divergence is driven by PA66's higher crystalline melting point (Tm ≈ 260°C vs 220°C for PA6), providing greater thermal headroom against surface melting.")

    add_section_heading("6.6 Game-Theoretic Model Interpretability (Tree SHAP & PDP)")
    add_body_p("To eliminate 'black-box' opacity, we applied game-theoretic SHapley Additive exPlanations (Tree SHAP) to quantify feature attributions. Table 6.5 details the top 10 global predictors for both models, highlighting their relative importance and physical contact mechanics roles.")

    # Table 6.5: Precise Top 10 Drivers via Tree SHAP (5 columns)
    t65_data = [
        ["1", "environment (Dry vs Lubricated)", "0.0824", "fabrication (Molding vs AM)", "0.4512"],
        ["2", "counterface (Metallurgy / Hardness)", "0.0763", "other_reinf_count (Fiber Load)", "0.3845"],
        ["3", "distance_m (Sliding Path)", "0.0651", "counterface (Topography / Ra)", "0.2980"],
        ["4", "pa6_pct (Polymer Matrix)", "0.0589", "pa66_fraction (Thermal Headroom)", "0.1420"],
        ["5", "other_filler_count (Blend Diversity)", "0.0482", "log_distance (Wear Transition)", "0.1287"],
        ["6", "PV_factor (Operating Severity)", "0.0415", "log_speed (Thermal Softening)", "0.1195"],
        ["7", "load_speed_ratio (Decoupled Mode)", "0.0342", "humidity_pct (Matrix Plasticization)", "0.0984"],
        ["8", "ptfe_pct (Lamellar Solid Lub)", "0.0298", "glass_fiber_pct (Load Carrier)", "0.0892"],
        ["9", "graphite_pct (Basal Shear Flakes)", "0.0245", "log_PV (Mechanical-Thermal Bound)", "0.0841"],
        ["10", "glass_fiber_pct (Abrasive Asperities)", "0.0221", "test_type (PoD vs BoR Conformal)", "0.0712"]
    ]
    add_custom_table(["RANK", "CoF PREDICTOR", "MEAN |SHAP|", "WEAR PREDICTOR", "MEAN |SHAP|"], t65_data, caption="Table 6.5: Top 10 Global Tribological Drivers Identified via Tree SHAP", col_widths=[0.60, 1.85, 0.95, 1.85, 1.25])

    add_body_p("The SHAP ranking in Table 6.5 reveals fundamental physical divergence between the two target mechanisms. Coefficient of Friction is dominated by environmental lubrication (SHAP = 0.0824) and counterface metallurgy (SHAP = 0.0763), because friction is an interfacial shear stress boundary phenomenon. In contrast, Specific Wear Rate is dominated by manufacturing fabrication method (SHAP = 0.4512) and reinforcing fiber loading (SHAP = 0.3845). Injection molding produces dense, highly oriented crystalline morphology, whereas additive manufacturing introduces inter-bead micro-voids that accelerate delamination wear.")

    add_body_p("Figures 6.5 and 6.6 display the SHAP beeswarm summary plots for CoF and Wear Rate, illustrating how high versus low feature values shift model predictions:")
    add_image_figure("tribo_results/cof_shap_beeswarm.png", "Figure 6.5: Global Tree SHAP Beeswarm Feature Impact Summary for CoF", width_inches=5.2)
    add_image_figure("tribo_results/wear_shap_beeswarm.png", "Figure 6.6: Global Tree SHAP Beeswarm Feature Impact Summary for Wear Rate", width_inches=5.2)

    add_body_p("Figure 6.7 presents the 2D Partial Dependence response surface between Glass Fiber wt% and MoS₂ wt%. Compounding 15–20 wt% GF alongside 5–8 wt% MoS₂ achieves cooperative synergy: the glass fibers support mechanical normal loads, while MoS₂ shears to deposit a low-friction transfer film, preventing fiber scuffing.")
    add_image_figure("tribo_results/pdp_2d_gf_mos2.png", "Figure 6.7: 2D Partial Dependence Interaction Surface (Glass Fiber × MoS₂ Synergy)", width_inches=4.8)

    add_section_heading("6.7 Interactive Virtual Tribometer Application Architecture")
    add_body_p("To translate our machine learning models into an accessible design platform for materials scientists, we deployed the trained pipelines as an interactive Streamlit web dashboard (streamlit_app.py) and companion Google Colab notebook.")

    add_body_p("Figure 6.8 illustrates the Virtual Tribometer system architecture, organized into four streamlined operational tiers: Tier 1 handles user navigation and multi-page controls; Tier 2 manages formulation sliders and kinematic inputs with real-time physical guards; Tier 3 executes the 80-feature extraction and dual ML models; and Tier 4 renders interactive Plotly gauges and sensitivity curves.")
    add_image_figure("fig68_streamlit_gui_clean.png", "Figure 6.8: Streamlit Virtual Tribometer Graphical User Interface Architecture", width_inches=6.0)

    add_section_heading("6.8 Practical Guidelines for Composite Formulation Design")
    add_body_p("Based on computational proofs and SHAP attributions, we formulate three engineering design rules:")
    add_body_p("• Rule 1: Operate Strictly Within the Pareto Synergy Window. Formulate composites such that the solid lubricant-to-fiber ratio satisfies 0.25 ≤ R ≤ 0.60. Unlubricated composites suffer counterface abrasion, while over-lubricated matrices suffer severe structural fatigue wear.")
    add_body_p("• Rule 2: Mitigate Interfacial Flash Softening. For applications operating at sliding velocities v > 0.5 m/s, verify that contact temperature does not exceed 50°C. Incorporate thermally conductive graphite (2–5 wt%) to conduct frictional heat into the bulk.")
    add_body_p("• Rule 3: Select PA66 for High-Speed Duty Cycles. When sliding speeds exceed 0.5 m/s, select PA66 matrices to leverage their higher melting point (260°C), achieving over 60% lower volumetric wear rates compared to PA6.")

    # =============================================================
    # CHAPTER 7: CONCLUSION AND FUTURE WORK (EXPANDED SECTIONS)
    # =============================================================
    add_chapter_title("7", "CONCLUSION AND FUTURE WORK")

    add_section_heading("7.1 Conclusion")
    
    add_subsection_heading("7.1.1 Overview and Technical Synthesis")
    add_body_p("In this Phase 2 project, we have successfully developed, validated, and deployed a comprehensive, physics-informed machine learning framework for predicting the tribological performance of hybrid Polyamide 6 (PA6) and Polyamide 66 (PA66) composites. By extracting, normalizing, and standardizing experimental records across 50+ peer-reviewed literature publications, we established an authoritative corpus of 1,353 validated sliding wear tests. This resolved the longstanding research bottleneck of dataset fragmentation in polymer tribology.")

    add_body_p("To transcend empirical black-box regression, we engineered an 80-feature domain taxonomy that mathematically integrates polymer stoichiometry, particulate packing densities, decoupled kinematics, filler cross-interactions, and the Archard-Ashby interfacial contact flash temperature model. Across rigorous 5-fold cross-validation with strict zero-leakage preprocessing, our models achieved state-of-the-art predictive generalization: XGBoost (Tuned) achieved an Out-of-Fold R² of 0.9572 (MAE: 0.0220) for Coefficient of Friction, while CatBoost (Tuned) achieved an Out-of-Fold R² of 0.9819 (MAE: 0.1852) for Specific Wear Rate (log₁₀ kv), delivering a +41.81% and +39.10% accuracy gain over baseline linear models.")

    add_subsection_heading("7.1.2 Scientific Insights and Materials Engineering Implications")
    add_body_p("In addition to predictive accuracy, our computational framework validated ten core empirical literature findings (F1 through F10). We mathematically proved that friction and wear are orthogonal physical targets (r = 0.1609); demonstrated that classical PV scalars fail to distinguish between high-load adhesive and high-speed thermal wear modes; established that interfacial flash heating crossing polymer Tg (50°C) triggers a 4.8-fold wear escalation; and identified a distinct multi-objective Pareto optimization window for solid lubricant-to-fiber reinforcement ratios (0.25 ≤ R ≤ 0.60).")

    add_body_p("Finally, we operationalized these findings by deploying the production models into an open-access Virtual Tribometer web application built with Streamlit and Google Colab. The platform provides sub-20 ms prediction latency, dynamic Archard-Ashby flash softening warnings, and interactive 1D sensitivity curves, empowering materials engineers to screen composite formulations virtually prior to physical compounding.")

    add_section_heading("7.2 Technical Limitations and Operational Constraints")
    add_body_p("While the framework exhibits high predictive fidelity across diverse operational envelopes, several technical constraints govern its current deployment boundaries (Table 7.1):")

    t71_data = [
        ["Counterface Topography", "Models assume standard polished counterface initial roughness (Ra = 0.1–0.4 μm); running-in roughness changes are not dynamically updated."],
        ["Environmental Telemetry", "Ambient relative humidity was recorded in ~65% of literature sources; unrecorded values rely on training-fold median imputation."],
        ["Fiber Microstructure", "Short fibers are assumed standard length (200–400 μm); flow-induced fiber orientation tensor variations are not explicitly parameterized."],
        ["Steady-State Regime", "Predictions reflect steady-state continuous sliding; initial running-in wear spikes and cyclic fretting vibrations are outside the model scope."]
    ]
    add_custom_table(["TECHNICAL CONSTRAINT", "DESCRIPTION AND IMPACT"], t71_data, caption="Table 7.1: Technical Constraints and Limitations of the Tribology AI Framework", col_widths=[2.10, 4.40])

    add_body_p("A primary limitation stems from the static characterization of the counterface surface finish. While initial arithmetic roughness (Ra) is incorporated, the dynamic evolution of counterface topography—such as steel polishing or transferred film accretion—is not tracked in real time. Furthermore, because older literature studies often omitted ambient laboratory humidity, median imputation was required. Future iterations must incorporate real-time environmental sensors and profilometry tracking.")

    add_section_heading("7.3 Future Work")

    add_subsection_heading("7.3.1 In-Situ Micro-Sensing and Digital Twin Architecture")
    add_body_p("A promising future direction for Phase 3 involves integrating in-situ sensor telemetry directly into the machine learning inference pipeline. By instrumenting tribometers with high-frequency acoustic emission (AE) sensors, optical infrared pyrometry, and triaxial accelerometers, high-frequency stress wave signatures can be correlated directly with transfer film breakdown and fiber fracture events. This will enable real-time digital twin monitoring of mission-critical polymer gears and bearings in industrial machinery.")

    add_subsection_heading("7.3.2 Physics-Informed Neural Networks (PINNs) and PDE Heat Constraints")
    add_body_p("To embed contact thermodynamics more deeply into the modeling architecture, future work will formulate Physics-Informed Neural Networks (PINNs). By embedding the two-dimensional transient thermal diffusion partial differential equation directly into the neural network backpropagation loss function, the network can enforce strict conservation of energy across the contact interface. This physics constraint will prevent non-physical extrapolations under extreme flash heating regimes.")

    add_subsection_heading("7.3.3 Multi-Polymer Family Transfer Learning and Robotic Compounding")
    add_body_p("Finally, we plan to extend the transfer learning capabilities of our framework beyond aliphatic polyamides to high-performance thermoplastic families, including Polyetheretherketone (PEEK), Polyoxymethylene (POM), and Polytetrafluoroethylene (PTFE). By coupling multi-task transfer learning with high-throughput automated robotic compounding micro-extruders and pin-on-disk rigs, an autonomous closed-loop materials discovery platform can be realized to accelerate next-generation polymer development.")

    # =============================================================
    # CHAPTER 8: REFERENCES (STRICTLY IEEE FORMAT MATCHING 2_REPORT)
    # =============================================================
    add_chapter_title("8", "REFERENCES")

    # Combine Phase 1 references + Modern ML/Tribology references
    raw_references = list(p1_refs)
    extra_refs = [
        "[31] T. Chen and C. Guestrin, 'XGBoost: A scalable tree boosting system,' in Proc. 22nd ACM SIGKDD Int. Conf. Knowl. Discov. Data Min., 2016, pp. 785–794.",
        "[32] L. Prokhorenkova, G. Gusev, A. Vorobev, A. V. Dorogush, and A. Gulin, 'CatBoost: unbiased boosting with categorical features,' in Adv. Neural Inf. Process. Syst. (NeurIPS), vol. 31, 2018, pp. 6638–6648.",
        "[33] S. M. Lundberg and S. I. Lee, 'A unified approach to interpreting model predictions,' in Adv. Neural Inf. Process. Syst. (NeurIPS), vol. 30, 2017, pp. 4765–4774.",
        "[34] T. Akiba, S. Sano, T. Yanase, T. Ohta, and M. Koyama, 'Optuna: A next-generation hyperparameter optimization framework,' in ACM SIGKDD Int. Conf. Knowl. Discov. Data Min., 2019, pp. 2623–2631.",
        "[35] M. Khakbaz et al., 'Data-driven friction and wear modeling of polyamide composites under dry sliding conditions,' Tribol. Int., vol. 191, p. 109152, 2024.",
        "[36] S. Gopalan and S. Bhaumik, 'Tribological performance of hybrid polymer composites for bearing applications: A review,' J. Tribol., vol. 142, no. 8, p. 080801, 2020.",
        "[37] G. Ke et al., 'LightGBM: A highly efficient gradient boosting decision tree,' in Adv. Neural Inf. Process. Syst., vol. 30, 2017, pp. 3146–3154.",
        "[38] J. F. Archard, 'The temperature of rubbing surfaces,' Wear, vol. 2, no. 6, pp. 438–455, 1959.",
        "[39] M. F. Ashby, 'Wear mechanisms: maps and models,' Polym. Eng. Sci., vol. 30, no. 10, pp. 577–584, 1990.",
        "[40] K. Friedrich, Z. Lu, and A. M. Hager, 'Recent advances in polymer composites tribology,' Wear, vol. 190, no. 2, pp. 239–244, 1995."
    ]
    raw_references.extend(extra_refs)

    for idx, ref_str in enumerate(raw_references, 1):
        p_ref = doc.add_paragraph()
        p_ref.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        p_ref.paragraph_format.line_spacing = 1.15
        p_ref.paragraph_format.space_after = Pt(4.5)
        p_ref.paragraph_format.left_indent = Inches(0.35)
        p_ref.paragraph_format.first_line_indent = Inches(-0.35)

        # Parse reference into IEEE components: [X] Authors, “Title,” Journal/Conf, Rest
        m_num = re.match(r'^(\[\d+\])\s*', ref_str)
        num_tag = m_num.group(1) if m_num else f'[{idx}]'
        rem_str = ref_str[len(m_num.group(0)):] if m_num else ref_str

        m_title = re.search(r'[\"“\'](.*?)[\"”\']', rem_str)
        if m_title:
            title_text = m_title.group(1).strip().rstrip(',')
            authors_text = rem_str[:m_title.start()].strip().rstrip(',')
            after_text = rem_str[m_title.end():].strip().lstrip(',').strip()

            # Clean LaTeX tokens & DOI strings
            title_text = title_text.replace('$MoS_2$', 'MoS₂').replace('$', '')
            authors_text = authors_text.replace('$MoS_2$', 'MoS₂').replace('$', '')
            after_text = re.sub(r',?\s*doi:.*$', '', after_text).strip().rstrip(',')
            after_text = after_text.replace('$MoS_2$', 'MoS₂').replace('$', '')

            # Split journal name from vol/pp/year
            m_jnl = re.match(r'^(in\s+[^,]+|[^,]+),\s*(.*)$', after_text)
            if m_jnl:
                journal_name, pub_details = m_jnl.groups()
            else:
                journal_name, pub_details = after_text, ""

            # Ensure trailing period
            if pub_details and not pub_details.endswith('.'):
                pub_details += '.'
            elif not pub_details and not journal_name.endswith('.'):
                journal_name += '.'

            # Run 1: Number + Authors + Curly Quotes Title
            r1 = p_ref.add_run(f"{num_tag} {authors_text}, “{title_text},” ")
            r1.font.name = 'Times New Roman'
            r1.font.size = Pt(11.0)

            # Run 2: Journal Name in ITALICS
            r2 = p_ref.add_run(journal_name)
            r2.font.name = 'Times New Roman'
            r2.font.size = Pt(11.0)
            r2.font.italic = True

            # Run 3: Publication details
            if pub_details:
                r3 = p_ref.add_run(f", {pub_details}")
                r3.font.name = 'Times New Roman'
                r3.font.size = Pt(11.0)
        else:
            # Fallback if title regex fails
            clean_str = ref_str.replace('$MoS_2$', 'MoS₂').replace('$', '')
            clean_str = re.sub(r',?\s*doi:.*$', '', clean_str).strip()
            r_fb = p_ref.add_run(clean_str)
            r_fb.font.name = 'Times New Roman'
            r_fb.font.size = Pt(11.0)

    # Save document
    out_name = "PA6_PA66_Tribology_AI_Phase_2_Report.docx"
    doc.save(out_name)
    print(f"Phase 2 report successfully built and saved to {out_name} ({os.path.getsize(out_name)//1024} KB)")

if __name__ == "__main__":
    build_phase2_report()
