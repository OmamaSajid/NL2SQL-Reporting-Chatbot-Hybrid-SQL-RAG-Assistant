# # from flask import Flask, render_template, request, jsonify, send_file, send_from_directory
# # import csv
# # import json
# # import io
# # import os
# # import traceback
# # from flask_limiter import Limiter
# # from flask_limiter.util import get_remote_address
# # from datetime import datetime  # ← ADD THIS LINE with other imports

# # try:
# #     from reportlab.lib import colors
# #     from reportlab.lib.pagesizes import letter
# #     from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
# #     from reportlab.lib.styles import getSampleStyleSheet
# #     REPORTLAB_AVAILABLE = True
# # except ImportError:
# #     REPORTLAB_AVAILABLE = False
# # from flask_limiter.util import get_remote_address

# # from workflows.main_workflow import run_query
# # from knowledge.admin_routes import admin_bp

# # app = Flask(__name__)
# # app.config['TEMPLATES_AUTO_RELOAD'] = True
# # app.register_blueprint(admin_bp)

# # def get_real_ip():
# #     return request.headers.get('X-Forwarded-For', get_remote_address()).split(',')[0].strip()

# # limiter = Limiter(
# #     key_func=get_real_ip,
# #     app=app,
# #     default_limits=[]
# # )

# # @app.errorhandler(429)
# # def ratelimit_handler(e):
# #     return jsonify({
# #         "success": False,
# #         "error": "Too many requests. Please wait a moment before trying again."
# #     }), 429

# # @app.route("/")
# # def index():
# #     return render_template("index.html")

# # @app.route("/query", methods=["POST"])
# # @limiter.limit("10 per minute")
# # def query():
# #     try:
# #         data = request.json or {}
# #         question = data.get("question", "").strip()

# #         if not question:
# #             return jsonify({
# #                 "success": False,
# #                 "message": "Please enter a question."
# #             }), 200

# #         # Execute the unified workflow (handles SQL, POLICY, HYBRID, OUT_OF_SCOPE)
# #         result = run_query(question)

# #         # Pass the unified dictionary directly to the client
# #         return jsonify(result), 200

# #     except Exception as e:
# #         app.logger.error(f"Route /query crashed for question '{request.json.get('question', '')}': {e}\n{traceback.format_exc()}")
# #         return jsonify({
# #             "success": False,
# #             "message": "I encountered an issue retrieving that data. Please try rephrasing your question."
# #         }), 200


# # @app.route("/export", methods=["POST"])
# # def export():
# #     data    = request.json or {}
# #     fmt     = data.get("format", "csv")
# #     columns = data.get("columns", [])
# #     rows    = data.get("rows",    [])
# #     question = data.get("question", "Query Results")
# #     data_quality = data.get("data_quality", {"total_issues": 0, "issues": [], "by_column": {}})
# #     sql      = data.get("sql", "")

# #     def anomaly_rows():
# #         """Return plain-text lines summarising every anomaly."""
# #         issues = data_quality.get("issues", [])
# #         if not issues:
# #             return ["No anomalies detected."]
# #         lines = [f"Total issues: {data_quality.get('total_issues', 0)}"]
# #         for iss in issues:
# #             lines.append(
# #                 f"Row {iss['row_index'] + 1} | Column: {iss['column']} | "
# #                 f"Type: {iss['issue_type']} | Value: \"{iss['value']}\" | {iss['detail']}"
# #             )
# #         return lines

# #     if fmt == "csv":
# #         output = io.StringIO()
# #         writer = csv.writer(output)
# #         writer.writerow(columns)
# #         writer.writerows([[row.get(col) for col in columns] for row in rows])
# #         writer.writerow([])
# #         writer.writerow(["--- DATA QUALITY REPORT ---"])
# #         for line in anomaly_rows():
# #             writer.writerow([line])
# #         mem = io.BytesIO(output.getvalue().encode("utf-8-sig"))
# #         return send_file(mem, mimetype="text/csv",
# #                          as_attachment=True, download_name="uoh_results.csv")

# #     elif fmt == "json":
# #         mem = io.BytesIO(json.dumps(rows, indent=2, ensure_ascii=False).encode("utf-8"))
# #         return send_file(mem, mimetype="application/json",
# #                          as_attachment=True, download_name="uoh_results.json")

# #     elif fmt == "excel":
# #         try:
# #             import openpyxl
# #             wb = openpyxl.Workbook()
# #             ws = wb.active
# #             ws.title = "Results"
# #             ws.append(columns)
# #             for row in rows:
# #                 ws.append([row.get(col) for col in columns])
# #             mem = io.BytesIO()
# #             wb.save(mem)
# #             mem.seek(0)
# #             return send_file(
# #                 mem,
# #                 mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
# #                 as_attachment=True,
# #                 download_name="uoh_results.xlsx"
# #             )
# #         except ImportError:
# #             output = io.StringIO()
# #             writer = csv.writer(output)
# #             writer.writerow(columns)
# #             writer.writerows([[row.get(col) for col in columns] for row in rows])
# #             mem = io.BytesIO(output.getvalue().encode("utf-8-sig"))
# #             return send_file(mem, mimetype="text/csv",
# #                              as_attachment=True, download_name="uoh_results.csv")

# #     elif fmt == "docx":
# #         try:
# #             from docx import Document
# #             from docx.shared import Pt, RGBColor

# #             document = Document()

# #             document.add_heading("University of Haripur \u2014 Query Results", level=1)

# #             p = document.add_paragraph()
# #             run = p.add_run(question)
# #             run.font.size = Pt(11)

# #             if sql:
# #                 sql_p = document.add_paragraph()
# #                 sql_run = sql_p.add_run(f"SQL: {sql}")
# #                 sql_run.font.size = Pt(9)
# #                 sql_run.font.color.rgb = RGBColor(0x3B, 0x6F, 0xD4)

# #             document.add_paragraph()

# #             if columns:
# #                 table = document.add_table(rows=1, cols=len(columns))
# #                 table.style = "Light Grid Accent 1"
# #                 hdr_cells = table.rows[0].cells
# #                 for i, col in enumerate(columns):
# #                     hdr_cells[i].text = str(col)

# #                 for row in rows:
# #                     row_cells = table.add_row().cells
# #                     for i, col in enumerate(columns):
# #                         val = row.get(col)
# #                         row_cells[i].text = "" if val is None else str(val)

# #             document.add_paragraph()
# #             footer = document.add_paragraph(f"{len(rows)} row(s) returned · Generated by UOH NL2SQL Chatbot")

# #             mem = io.BytesIO()
# #             document.save(mem)
# #             mem.seek(0)
# #             return send_file(
# #                 mem,
# #                 mimetype="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
# #                 as_attachment=True,
# #                 download_name="uoh_results.docx"
# #             )
# #         except ImportError:
# #             output = io.StringIO()
# #             writer = csv.writer(output)
# #             writer.writerow(columns)
# #             writer.writerows([[row.get(col) for col in columns] for row in rows])
# #             mem = io.BytesIO(output.getvalue().encode("utf-8-sig"))
# #             return send_file(mem, mimetype="text/csv",
# #                              as_attachment=True, download_name="uoh_results.csv")

# #     elif fmt == "html":
# #         thead = "".join(f"<th>{c}</th>" for c in columns)
# #         tbody = "".join(
# #             "<tr>" + "".join(f"<td>{row.get(col, '')}</td>" for col in columns) + "</tr>"
# #             for row in rows
# #         )
# #         html = f"""<!DOCTYPE html>
# # <html lang="en">
# # <head>
# #   <meta charset="UTF-8">
# #   <title>UOH Query Results</title>
# # </head>
# # <body>
# #   <h1>University of Haripur — Query Results</h1>
# # </body>
# # </html>"""

# #         mem = io.BytesIO(html.encode("utf-8"))
# #         return send_file(mem, mimetype="text/html",
# #                          as_attachment=True, download_name="uoh_results.html")

# #     elif fmt == "txt":
# #         lines = [question, "", f"SQL: {sql}", "", "\t".join(columns)]
# #         for row in rows:
# #             lines.append("\t".join(str(row.get(col, "")) for col in columns))
# #         lines.append(f"\n{len(rows)} row(s) returned")
# #         mem = io.BytesIO("\n".join(lines).encode("utf-8"))
# #         return send_file(mem, mimetype="text/plain",
# #                          as_attachment=True, download_name="uoh_results.txt")

# #     elif fmt == "pdf":
# #         if not REPORTLAB_AVAILABLE:
# #             return jsonify({"error": "PDF generation library not installed."}), 500

# #         mem = io.BytesIO()
# #         doc = SimpleDocTemplate(mem, pagesize=letter)
# #         elements = []

# #         elements.append(Paragraph("University of Haripur — Query Results", getSampleStyleSheet()['Heading1']))

# #         table_data = [columns]
# #         for row in rows:
# #             table_data.append([str(row.get(col, "")) for col in columns])

# #         t = Table(table_data)
# #         elements.append(t)

# #         doc.build(elements)
# #         mem.seek(0)

# #         return send_file(mem, mimetype="application/pdf",
# #                          as_attachment=True, download_name="uoh_results.pdf")

# #     return jsonify({"error": f"Unsupported format: {fmt}"}), 400

# # @app.route("/logo")
# # def serve_logo():
# #     """Serve the UOH logo image from the templates directory."""
# #     templates_dir = os.path.join(app.root_path, 'templates')
# #     for fname in ('logo.jpeg', 'logo.jpg', 'logo.png'):
# #         if os.path.exists(os.path.join(templates_dir, fname)):
# #             return send_from_directory(templates_dir, fname)
# #     # Fallback: check static folder
# #     static_dir = os.path.join(app.root_path, 'static')
# #     for fname in ('logo.jpeg', 'logo.jpg', 'logo.png'):
# #         if os.path.exists(os.path.join(static_dir, fname)):
# #             return send_from_directory(static_dir, fname)
# #     return '', 404


# # @app.route("/admin")
# # def admin_panel():
# #     return render_template("admin.html")

# # if __name__ == "__main__":
# #     app.run(debug=False, port=5000)
# from flask import Flask, render_template, request, jsonify, send_file, send_from_directory
# import csv
# import json
# import io
# import os
# import traceback
# from datetime import datetime
# from flask_limiter import Limiter
# from flask_limiter.util import get_remote_address

# try:
#     from reportlab.lib import colors
#     from reportlab.lib.pagesizes import letter
#     from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
#     from reportlab.lib.styles import getSampleStyleSheet
#     REPORTLAB_AVAILABLE = True
# except ImportError:
#     REPORTLAB_AVAILABLE = False

# from workflows.main_workflow import run_query
# from knowledge.admin_routes import admin_bp

# app = Flask(__name__)
# app.config['TEMPLATES_AUTO_RELOAD'] = True
# app.register_blueprint(admin_bp)

# def get_real_ip():
#     return request.headers.get('X-Forwarded-For', get_remote_address()).split(',')[0].strip()

# limiter = Limiter(
#     key_func=get_real_ip,
#     app=app,
#     default_limits=[]
# )

# @app.errorhandler(429)
# def ratelimit_handler(e):
#     return jsonify({
#         "success": False,
#         "error": "Too many requests. Please wait a moment before trying again."
#     }), 429

# @app.route("/")
# def index():
#     return render_template("index.html")

# @app.route("/query", methods=["POST"])
# @limiter.limit("10 per minute")
# def query():
#     try:
#         data = request.json or {}
#         question = data.get("question", "").strip()

#         if not question:
#             return jsonify({
#                 "success": False,
#                 "message": "Please enter a question."
#             }), 200

#         result = run_query(question)
#         return jsonify(result), 200

#     except Exception as e:
#         app.logger.error(f"Route /query crashed for question '{request.json.get('question', '')}': {e}\n{traceback.format_exc()}")
#         return jsonify({
#             "success": False,
#             "message": "I encountered an issue retrieving that data. Please try rephrasing your question."
#         }), 200


# @app.route("/export", methods=["POST"])
# def export():
#     data = request.json or {}
#     fmt = data.get("format", "csv")
#     columns = data.get("columns", [])
#     rows = data.get("rows", [])
#     question = data.get("question", "Query Results")
#     data_quality = data.get("data_quality", {"total_issues": 0, "issues": [], "by_column": {}})
#     sql = data.get("sql", "")

#     def format_anomaly_report():
#         """Return formatted anomaly report lines."""
#         issues = data_quality.get("issues", [])
#         if not issues:
#             return ["✅ No data quality anomalies detected."]
        
#         lines = []
#         lines.append("=" * 70)
#         lines.append("DATA QUALITY ANOMALY REPORT")
#         lines.append("=" * 70)
#         lines.append(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
#         lines.append(f"Total anomalies detected: {data_quality.get('total_issues', 0)}")
#         lines.append(f"Columns affected: {len(data_quality.get('by_column', {}))}")
#         lines.append("")
#         lines.append("┌─────────┬───────────────┬──────────────────┬────────────────────────────────────┐")
#         lines.append("│ Row     │ Column        │ Issue Type       │ Description                        │")
#         lines.append("├─────────┼───────────────┼──────────────────┼────────────────────────────────────┤")
#         for iss in issues:
#             row = str(iss['row_index'] + 1).ljust(7)
#             col = (iss['column'][:13]).ljust(13)
#             issue_type = iss['issue_type'].replace('_', ' ').ljust(16)
#             detail = (iss['detail'][:38] + '...') if len(iss['detail']) > 38 else iss['detail']
#             lines.append(f"│ {row} │ {col} │ {issue_type} │ {detail.ljust(38)} │")
#         lines.append("└─────────┴───────────────┴──────────────────┴────────────────────────────────────┘")
#         lines.append("")
#         lines.append("Legend:")
#         lines.append("  • missing_value   - NULL, empty string, or whitespace-only value")
#         lines.append("  • placeholder_value - Sentinel/garbage values (N/A, -, 000, unknown, etc.)")
#         lines.append("  • type_mismatch   - Non-numeric value in a column that is mostly numeric")
#         lines.append("")
#         lines.append("Recommendation: Review the flagged rows and correct the data in the source database.")
#         lines.append("=" * 70)
#         return lines

#     # ─── CSV Export ──────────────────────────────────────────────
#     if fmt == "csv":
#         output = io.StringIO()
#         writer = csv.writer(output)
        
#         writer.writerow(columns)
#         writer.writerows([[row.get(col) for col in columns] for row in rows])
#         writer.writerow([])
        
#         for line in format_anomaly_report():
#             writer.writerow([line])
        
#         mem = io.BytesIO(output.getvalue().encode("utf-8-sig"))
#         return send_file(mem, mimetype="text/csv",
#                          as_attachment=True, download_name="uoh_results.csv")

#     # ─── JSON Export ─────────────────────────────────────────────
#     elif fmt == "json":
#         export_data = {
#             "data": rows,
#             "question": question,
#             "sql": sql,
#             "row_count": len(rows),
#             "data_quality": data_quality
#         }
#         mem = io.BytesIO(json.dumps(export_data, indent=2, ensure_ascii=False).encode("utf-8"))
#         return send_file(mem, mimetype="application/json",
#                          as_attachment=True, download_name="uoh_results.json")

#     # ─── Excel Export ────────────────────────────────────────────
#     elif fmt == "excel":
#         try:
#             import openpyxl
#             from openpyxl.styles import PatternFill, Font, Alignment
            
#             wb = openpyxl.Workbook()
            
#             # Data Sheet
#             ws_data = wb.active
#             ws_data.title = "Data"
#             ws_data.append(columns)
#             for row in rows:
#                 ws_data.append([row.get(col) for col in columns])
            
#             # Anomaly Report Sheet
#             ws_anomaly = wb.create_sheet("Anomaly Report")
            
#             issues = data_quality.get("issues", [])
            
#             if issues:
#                 ws_anomaly['A1'] = "DATA QUALITY ANOMALY REPORT"
#                 ws_anomaly['A1'].font = Font(size=16, bold=True, color="991B1B")
#                 ws_anomaly.merge_cells('A1:E1')
                
#                 ws_anomaly['A2'] = f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
#                 ws_anomaly['A2'].font = Font(size=10, italic=True)
#                 ws_anomaly.merge_cells('A2:E2')
                
#                 ws_anomaly['A3'] = f"Total Anomalies: {data_quality.get('total_issues', 0)}"
#                 ws_anomaly['A3'].font = Font(size=12, bold=True)
#                 ws_anomaly['A4'] = f"Columns affected: {len(data_quality.get('by_column', {}))}"
#                 ws_anomaly.merge_cells('A4:E4')
                
#                 headers = ["Row", "Column", "Issue Type", "Value", "Description"]
#                 for col_idx, header in enumerate(headers, 1):
#                     cell = ws_anomaly.cell(row=6, column=col_idx, value=header)
#                     cell.font = Font(bold=True, color="FFFFFF")
#                     cell.fill = PatternFill(start_color="DC2626", end_color="DC2626", fill_type="solid")
#                     cell.alignment = Alignment(horizontal="center")
                
#                 for idx, iss in enumerate(issues, 7):
#                     ws_anomaly.cell(row=idx, column=1, value=iss['row_index'] + 1)
#                     ws_anomaly.cell(row=idx, column=2, value=iss['column'])
#                     ws_anomaly.cell(row=idx, column=3, value=iss['issue_type'].replace('_', ' '))
#                     ws_anomaly.cell(row=idx, column=4, value=iss['value'] or 'NULL')
#                     ws_anomaly.cell(row=idx, column=5, value=iss['detail'])
                
#                 legend_row = len(issues) + 9
#                 ws_anomaly.cell(row=legend_row, column=1, value="Legend:")
#                 ws_anomaly.cell(row=legend_row, column=1).font = Font(bold=True)
#                 ws_anomaly.cell(row=legend_row+1, column=1, value="• missing_value - NULL, empty, or whitespace-only")
#                 ws_anomaly.cell(row=legend_row+2, column=1, value="• placeholder_value - Sentinels (N/A, -, 000, unknown)")
#                 ws_anomaly.cell(row=legend_row+3, column=1, value="• type_mismatch - Non-numeric in numeric column")
                
#                 ws_anomaly.cell(row=legend_row+5, column=1, value="Recommendation: Review flagged rows and correct data in source database.")
#                 ws_anomaly.cell(row=legend_row+5, column=1).font = Font(bold=True, color="991B1B")
                
#                 for col in range(1, 6):
#                     ws_anomaly.column_dimensions[chr(64 + col).width] = 25
#             else:
#                 ws_anomaly['A1'] = "✅ No data quality anomalies detected."
#                 ws_anomaly['A1'].font = Font(size=14, bold=True, color="059669")
            
#             mem = io.BytesIO()
#             wb.save(mem)
#             mem.seek(0)
#             return send_file(
#                 mem,
#                 mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
#                 as_attachment=True,
#                 download_name="uoh_results.xlsx"
#             )
#         except ImportError:
#             output = io.StringIO()
#             writer = csv.writer(output)
#             writer.writerow(columns)
#             writer.writerows([[row.get(col) for col in columns] for row in rows])
#             writer.writerow([])
#             for line in format_anomaly_report():
#                 writer.writerow([line])
#             mem = io.BytesIO(output.getvalue().encode("utf-8-sig"))
#             return send_file(mem, mimetype="text/csv",
#                              as_attachment=True, download_name="uoh_results.csv")

#     # ─── DOCX Export ─────────────────────────────────────────────
#     elif fmt == "docx":
#         try:
#             from docx import Document
#             from docx.shared import Pt, RGBColor, Inches
#             from docx.enum.text import WD_ALIGN_PARAGRAPH

#             document = Document()

#             title = document.add_heading("University of Haripur — Query Results", level=1)
#             title.alignment = WD_ALIGN_PARAGRAPH.CENTER

#             p = document.add_paragraph()
#             run = p.add_run(f"Question: {question}")
#             run.font.size = Pt(11)
#             run.font.bold = True

#             if sql:
#                 sql_p = document.add_paragraph()
#                 sql_run = sql_p.add_run(f"SQL: {sql}")
#                 sql_run.font.size = Pt(9)
#                 sql_run.font.color.rgb = RGBColor(0x3B, 0x6F, 0xD4)
#                 sql_run.font.italic = True

#             document.add_paragraph()

#             if columns:
#                 table = document.add_table(rows=1, cols=len(columns))
#                 table.style = "Light Grid Accent 1"
#                 hdr_cells = table.rows[0].cells
#                 for i, col in enumerate(columns):
#                     hdr_cells[i].text = str(col)
#                     hdr_cells[i].paragraphs[0].runs[0].font.bold = True

#                 for row in rows:
#                     row_cells = table.add_row().cells
#                     for i, col in enumerate(columns):
#                         val = row.get(col)
#                         row_cells[i].text = "" if val is None else str(val)

#             document.add_paragraph()

#             issues = data_quality.get("issues", [])
#             if issues:
#                 document.add_heading("Data Quality Anomaly Report", level=2)
                
#                 summary_p = document.add_paragraph()
#                 summary_p.add_run(f"Total anomalies detected: {data_quality.get('total_issues', 0)}").bold = True
#                 document.add_paragraph(f"Columns affected: {len(data_quality.get('by_column', {}))}")
#                 document.add_paragraph(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
#                 document.add_paragraph()
                
#                 anomaly_table = document.add_table(rows=1, cols=5)
#                 anomaly_table.style = "Light Grid Accent 1"
#                 hdr = anomaly_table.rows[0].cells
#                 headers = ["Row", "Column", "Issue Type", "Value", "Description"]
#                 for i, h in enumerate(headers):
#                     hdr[i].text = h
#                     hdr[i].paragraphs[0].runs[0].font.bold = True
                
#                 for iss in issues:
#                     row_cells = anomaly_table.add_row().cells
#                     row_cells[0].text = str(iss['row_index'] + 1)
#                     row_cells[1].text = iss['column']
#                     row_cells[2].text = iss['issue_type'].replace('_', ' ')
#                     row_cells[3].text = iss['value'] or 'NULL'
#                     row_cells[4].text = iss['detail']
                
#                 document.add_paragraph()
                
#                 document.add_paragraph("Legend:", style='List Bullet')
#                 document.add_paragraph("missing_value - NULL, empty, or whitespace-only", style='List Bullet')
#                 document.add_paragraph("placeholder_value - Sentinels (N/A, -, 000, unknown)", style='List Bullet')
#                 document.add_paragraph("type_mismatch - Non-numeric in numeric column", style='List Bullet')
                
#                 document.add_paragraph()
#                 rec_p = document.add_paragraph()
#                 rec_p.add_run("Recommendation: Review the flagged rows and correct the data in the source database.").bold = True
#             else:
#                 document.add_heading("Data Quality", level=2)
#                 document.add_paragraph("✅ No data quality anomalies detected.")

#             document.add_paragraph()
#             footer = document.add_paragraph(f"{len(rows)} row(s) returned · Generated by UOH NL2SQL Chatbot")
#             footer.alignment = WD_ALIGN_PARAGRAPH.CENTER

#             mem = io.BytesIO()
#             document.save(mem)
#             mem.seek(0)
#             return send_file(
#                 mem,
#                 mimetype="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
#                 as_attachment=True,
#                 download_name="uoh_results.docx"
#             )
#         except ImportError:
#             output = io.StringIO()
#             writer = csv.writer(output)
#             writer.writerow(columns)
#             writer.writerows([[row.get(col) for col in columns] for row in rows])
#             writer.writerow([])
#             for line in format_anomaly_report():
#                 writer.writerow([line])
#             mem = io.BytesIO(output.getvalue().encode("utf-8-sig"))
#             return send_file(mem, mimetype="text/csv",
#                              as_attachment=True, download_name="uoh_results.csv")

#     # ─── HTML Export ─────────────────────────────────────────────
#     elif fmt == "html":
#         thead = "".join(f"<th>{c}</th>" for c in columns)
#         tbody = "".join(
#             "<tr>" + "".join(f"<td>{row.get(col, '')}</td>" for col in columns) + "</tr>"
#             for row in rows
#         )
        
#         issues = data_quality.get("issues", [])
#         anomaly_html = ""
#         if issues:
#             anomaly_rows_html = "".join(
#                 f"<tr><td>{iss['row_index'] + 1}</td><td>{iss['column']}</td>"
#                 f"<td>{iss['issue_type'].replace('_', ' ')}</td>"
#                 f"<td>{iss['value'] or 'NULL'}</td><td>{iss['detail']}</td></tr>"
#                 for iss in issues
#             )
#             anomaly_html = f"""
#             <h2 style="color:#991b1b;">Data Quality Anomaly Report</h2>
#             <p><strong>Total anomalies:</strong> {data_quality.get('total_issues', 0)}</p>
#             <p><strong>Columns affected:</strong> {len(data_quality.get('by_column', {}))}</p>
#             <p><strong>Generated:</strong> {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</p>
#             <table border="1" cellpadding="5" style="border-collapse:collapse;width:100%;">
#                 <tr style="background:#dc2626;color:white;">
#                     <th>Row</th><th>Column</th><th>Issue Type</th><th>Value</th><th>Description</th>
#                 </tr>
#                 {anomaly_rows_html}
#             </table>
#             <h3>Legend:</h3>
#             <ul>
#                 <li><strong>missing_value</strong> - NULL, empty string, or whitespace-only value</li>
#                 <li><strong>placeholder_value</strong> - Sentinel/garbage values (N/A, -, 000, unknown, etc.)</li>
#                 <li><strong>type_mismatch</strong> - Non-numeric value in a column that is mostly numeric</li>
#             </ul>
#             <p><strong>Recommendation:</strong> Review the flagged rows and correct the data in the source database.</p>
#             """
#         else:
#             anomaly_html = "<p style='color:#059669;font-weight:bold;'>✅ No data quality anomalies detected.</p>"
        
#         html = f"""<!DOCTYPE html>
# <html lang="en">
# <head>
#     <meta charset="UTF-8">
#     <title>UOH Query Results</title>
#     <style>
#         body {{ font-family: Arial, sans-serif; margin: 40px; }}
#         table {{ border-collapse: collapse; width: 100%; margin: 10px 0; }}
#         th, td {{ border: 1px solid #ddd; padding: 8px; text-align: left; }}
#         th {{ background-color: #0d2055; color: white; }}
#         h1 {{ color: #0d2055; }}
#         .anomaly {{ background-color: #fef2f2; border-left: 4px solid #dc2626; padding: 10px; margin: 20px 0; }}
#         .anomaly h2 {{ color: #991b1b; }}
#     </style>
# </head>
# <body>
#     <h1>University of Haripur — Query Results</h1>
#     <p><strong>Question:</strong> {question}</p>
#     <p><strong>SQL:</strong> <code>{sql}</code></p>
#     <p><strong>Rows returned:</strong> {len(rows)}</p>
#     <table>
#         <thead><tr>{thead}</tr></thead>
#         <tbody>{tbody}</tbody>
#     </table>
#     <hr>
#     <div class="anomaly">
#         <h2>📊 Data Quality Report</h2>
#         {anomaly_html}
#     </div>
#     <p style="color:#666;font-size:12px;">Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</p>
# </body>
# </html>"""

#         mem = io.BytesIO(html.encode("utf-8"))
#         return send_file(mem, mimetype="text/html",
#                          as_attachment=True, download_name="uoh_results.html")

#     # ─── TXT Export ──────────────────────────────────────────────
#     elif fmt == "txt":
#         lines = [
#             "=" * 70,
#             "UNIVERSITY OF HARIPUR - QUERY RESULTS",
#             "=" * 70,
#             f"Question: {question}",
#             f"SQL: {sql}",
#             f"Rows returned: {len(rows)}",
#             "",
#             "\t".join(columns)
#         ]
#         for row in rows:
#             lines.append("\t".join(str(row.get(col, "")) for col in columns))
        
#         lines.append("")
#         for line in format_anomaly_report():
#             lines.append(line)
        
#         mem = io.BytesIO("\n".join(lines).encode("utf-8"))
#         return send_file(mem, mimetype="text/plain",
#                          as_attachment=True, download_name="uoh_results.txt")

#     # ─── PDF Export ──────────────────────────────────────────────
#     elif fmt == "pdf":
#         if not REPORTLAB_AVAILABLE:
#             return jsonify({"error": "PDF generation library not installed."}), 500

#         mem = io.BytesIO()
#         doc = SimpleDocTemplate(mem, pagesize=letter)
#         elements = []
#         styles = getSampleStyleSheet()

#         elements.append(Paragraph("University of Haripur — Query Results", styles['Heading1']))
#         elements.append(Paragraph(f"Question: {question}", styles['Normal']))
#         if sql:
#             elements.append(Paragraph(f"SQL: {sql}", styles['Normal']))
#         elements.append(Spacer(1, 12))

#         table_data = [columns]
#         for row in rows:
#             table_data.append([str(row.get(col, "")) for col in columns])

#         t = Table(table_data)
#         t.setStyle(TableStyle([
#             ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#0d2055')),
#             ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
#             ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
#             ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
#             ('FONTSIZE', (0, 0), (-1, 0), 10),
#             ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
#             ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#f8f9fa')),
#             ('GRID', (0, 0), (-1, -1), 1, colors.HexColor('#d4dbe8')),
#         ]))
#         elements.append(t)
#         elements.append(Spacer(1, 12))

#         issues = data_quality.get("issues", [])
#         if issues:
#             elements.append(Paragraph("Data Quality Anomaly Report", styles['Heading2']))
#             elements.append(Paragraph(f"Total anomalies detected: {data_quality.get('total_issues', 0)}", styles['Normal']))
#             elements.append(Paragraph(f"Columns affected: {len(data_quality.get('by_column', {}))}", styles['Normal']))
#             elements.append(Paragraph(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}", styles['Normal']))
#             elements.append(Spacer(1, 6))

#             anomaly_table_data = [["Row", "Column", "Issue Type", "Value", "Description"]]
#             for iss in issues:
#                 anomaly_table_data.append([
#                     str(iss['row_index'] + 1),
#                     iss['column'],
#                     iss['issue_type'].replace('_', ' '),
#                     iss['value'] or 'NULL',
#                     iss['detail']
#                 ])

#             at = Table(anomaly_table_data)
#             at.setStyle(TableStyle([
#                 ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#dc2626')),
#                 ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
#                 ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
#                 ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
#                 ('FONTSIZE', (0, 0), (-1, 0), 8),
#                 ('BOTTOMPADDING', (0, 0), (-1, 0), 6),
#                 ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#fef2f2')),
#                 ('GRID', (0, 0), (-1, -1), 1, colors.HexColor('#fecaca')),
#             ]))
#             elements.append(at)
#             elements.append(Spacer(1, 6))

#             elements.append(Paragraph("Legend:", styles['Normal']))
#             elements.append(Paragraph("• missing_value - NULL, empty, or whitespace-only", styles['Normal']))
#             elements.append(Paragraph("• placeholder_value - Sentinels (N/A, -, 000, unknown)", styles['Normal']))
#             elements.append(Paragraph("• type_mismatch - Non-numeric in numeric column", styles['Normal']))
#             elements.append(Spacer(1, 6))
#             elements.append(Paragraph("Recommendation: Review the flagged rows and correct the data in the source database.", styles['Normal']))
#         else:
#             elements.append(Paragraph("✅ No data quality anomalies detected.", styles['Normal']))

#         elements.append(Spacer(1, 12))
#         elements.append(Paragraph(f"{len(rows)} row(s) returned · Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}", styles['Normal']))

#         doc.build(elements)
#         mem.seek(0)

#         return send_file(mem, mimetype="application/pdf",
#                          as_attachment=True, download_name="uoh_results.pdf")

#     return jsonify({"error": f"Unsupported format: {fmt}"}), 400


# @app.route("/logo")
# def serve_logo():
#     """Serve the UOH logo image from the templates directory."""
#     templates_dir = os.path.join(app.root_path, 'templates')
#     for fname in ('logo.jpeg', 'logo.jpg', 'logo.png'):
#         if os.path.exists(os.path.join(templates_dir, fname)):
#             return send_from_directory(templates_dir, fname)
#     static_dir = os.path.join(app.root_path, 'static')
#     for fname in ('logo.jpeg', 'logo.jpg', 'logo.png'):
#         if os.path.exists(os.path.join(static_dir, fname)):
#             return send_from_directory(static_dir, fname)
#     return '', 404


# @app.route("/admin")
# def admin_panel():
#     return render_template("admin.html")


# if __name__ == "__main__":
#     app.run(debug=False, port=5000)
# from flask import Flask, render_template, request, jsonify, send_file, send_from_directory
# import csv
# import json
# import io
# import os
# import traceback
# from datetime import datetime
# from flask_limiter import Limiter
# from flask_limiter.util import get_remote_address

# try:
#     from reportlab.lib import colors
#     from reportlab.lib.pagesizes import letter
#     from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
#     from reportlab.lib.styles import getSampleStyleSheet
#     REPORTLAB_AVAILABLE = True
# except ImportError:
#     REPORTLAB_AVAILABLE = False

# from workflows.main_workflow import run_query
# from knowledge.admin_routes import admin_bp

# app = Flask(__name__)
# app.config['TEMPLATES_AUTO_RELOAD'] = True
# app.register_blueprint(admin_bp)

# def get_real_ip():
#     return request.headers.get('X-Forwarded-For', get_remote_address()).split(',')[0].strip()

# limiter = Limiter(
#     key_func=get_real_ip,
#     app=app,
#     default_limits=[]
# )

# @app.errorhandler(429)
# def ratelimit_handler(e):
#     return jsonify({
#         "success": False,
#         "error": "Too many requests. Please wait a moment before trying again."
#     }), 429

# @app.route("/")
# def index():
#     return render_template("index.html")

# @app.route("/query", methods=["POST"])
# @limiter.limit("10 per minute")
# def query():
#     try:
#         data = request.json or {}
#         question = data.get("question", "").strip()

#         if not question:
#             return jsonify({
#                 "success": False,
#                 "message": "Please enter a question."
#             }), 200

#         result = run_query(question)
#         return jsonify(result), 200

#     except Exception as e:
#         app.logger.error(f"Route /query crashed for question '{request.json.get('question', '')}': {e}\n{traceback.format_exc()}")
#         return jsonify({
#             "success": False,
#             "message": "I encountered an issue retrieving that data. Please try rephrasing your question."
#         }), 200


# @app.route("/export", methods=["POST"])
# def export():
#     data = request.json or {}
#     fmt = data.get("format", "csv")
#     columns = data.get("columns", [])
#     rows = data.get("rows", [])
#     question = data.get("question", "Query Results")
#     data_quality = data.get("data_quality", {"total_issues": 0, "issues": [], "by_column": {}})
#     sql = data.get("sql", "")

#     def format_anomaly_report():
#         """Return formatted anomaly report lines."""
#         issues = data_quality.get("issues", [])
#         if not issues:
#             return ["✅ No data quality anomalies detected."]
        
#         lines = []
#         lines.append("=" * 70)
#         lines.append("DATA QUALITY ANOMALY REPORT")
#         lines.append("=" * 70)
#         lines.append(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
#         lines.append(f"Total anomalies detected: {data_quality.get('total_issues', 0)}")
#         lines.append(f"Columns affected: {len(data_quality.get('by_column', {}))}")
#         lines.append("")
#         lines.append("┌─────────┬───────────────┬──────────────────┬────────────────────────────────────┐")
#         lines.append("│ Row     │ Column        │ Issue Type       │ Description                        │")
#         lines.append("├─────────┼───────────────┼──────────────────┼────────────────────────────────────┤")
#         for iss in issues:
#             row = str(iss['row_index'] + 1).ljust(7)
#             col = (iss['column'][:13]).ljust(13)
#             issue_type = iss['issue_type'].replace('_', ' ').ljust(16)
#             detail = (iss['detail'][:38] + '...') if len(iss['detail']) > 38 else iss['detail']
#             lines.append(f"│ {row} │ {col} │ {issue_type} │ {detail.ljust(38)} │")
#         lines.append("└─────────┴───────────────┴──────────────────┴────────────────────────────────────┘")
#         lines.append("")
#         lines.append("Legend:")
#         lines.append("  • missing_value   - NULL, empty string, or whitespace-only value")
#         lines.append("  • placeholder_value - Sentinel/garbage values (N/A, -, 000, unknown, etc.)")
#         lines.append("  • type_mismatch   - Non-numeric value in a column that is mostly numeric")
#         lines.append("  • suspicious_value - Negative values, out-of-range values, invalid IDs")
#         lines.append("")
#         lines.append("Recommendation: Review the flagged rows and correct the data in the source database.")
#         lines.append("=" * 70)
#         return lines

#     # ─── CSV Export ──────────────────────────────────────────────
#     if fmt == "csv":
#         output = io.StringIO()
#         writer = csv.writer(output)
        
#         writer.writerow(columns)
#         writer.writerows([[row.get(col) for col in columns] for row in rows])
#         writer.writerow([])
        
#         for line in format_anomaly_report():
#             writer.writerow([line])
        
#         mem = io.BytesIO(output.getvalue().encode("utf-8-sig"))
#         return send_file(mem, mimetype="text/csv",
#                          as_attachment=True, download_name="uoh_results.csv")

#     # ─── JSON Export ─────────────────────────────────────────────
#     elif fmt == "json":
#         export_data = {
#             "data": rows,
#             "question": question,
#             "sql": sql,
#             "row_count": len(rows),
#             "data_quality": data_quality
#         }
#         mem = io.BytesIO(json.dumps(export_data, indent=2, ensure_ascii=False).encode("utf-8"))
#         return send_file(mem, mimetype="application/json",
#                          as_attachment=True, download_name="uoh_results.json")

#     # ─── Excel Export ────────────────────────────────────────────
#     elif fmt == "excel":
#         try:
#             import openpyxl
#             from openpyxl.styles import PatternFill, Font, Alignment
            
#             wb = openpyxl.Workbook()
            
#             # Data Sheet
#             ws_data = wb.active
#             ws_data.title = "Data"
#             ws_data.append(columns)
#             for row in rows:
#                 ws_data.append([row.get(col) for col in columns])
            
#             # Anomaly Report Sheet
#             ws_anomaly = wb.create_sheet("Anomaly Report")
            
#             issues = data_quality.get("issues", [])
            
#             if issues:
#                 ws_anomaly['A1'] = "DATA QUALITY ANOMALY REPORT"
#                 ws_anomaly['A1'].font = Font(size=16, bold=True, color="991B1B")
#                 ws_anomaly.merge_cells('A1:E1')
                
#                 ws_anomaly['A2'] = f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
#                 ws_anomaly['A2'].font = Font(size=10, italic=True)
#                 ws_anomaly.merge_cells('A2:E2')
                
#                 ws_anomaly['A3'] = f"Total Anomalies: {data_quality.get('total_issues', 0)}"
#                 ws_anomaly['A3'].font = Font(size=12, bold=True)
#                 ws_anomaly['A4'] = f"Columns affected: {len(data_quality.get('by_column', {}))}"
#                 ws_anomaly.merge_cells('A4:E4')
                
#                 headers = ["Row", "Column", "Issue Type", "Value", "Description"]
#                 for col_idx, header in enumerate(headers, 1):
#                     cell = ws_anomaly.cell(row=6, column=col_idx, value=header)
#                     cell.font = Font(bold=True, color="FFFFFF")
#                     cell.fill = PatternFill(start_color="DC2626", end_color="DC2626", fill_type="solid")
#                     cell.alignment = Alignment(horizontal="center")
                
#                 for idx, iss in enumerate(issues, 7):
#                     ws_anomaly.cell(row=idx, column=1, value=iss['row_index'] + 1)
#                     ws_anomaly.cell(row=idx, column=2, value=iss['column'])
#                     ws_anomaly.cell(row=idx, column=3, value=iss['issue_type'].replace('_', ' '))
#                     ws_anomaly.cell(row=idx, column=4, value=iss['value'] or 'NULL')
#                     ws_anomaly.cell(row=idx, column=5, value=iss['detail'])
                
#                 legend_row = len(issues) + 9
#                 ws_anomaly.cell(row=legend_row, column=1, value="Legend:")
#                 ws_anomaly.cell(row=legend_row, column=1).font = Font(bold=True)
#                 ws_anomaly.cell(row=legend_row+1, column=1, value="• missing_value - NULL, empty, or whitespace-only")
#                 ws_anomaly.cell(row=legend_row+2, column=1, value="• placeholder_value - Sentinels (N/A, -, 000, unknown)")
#                 ws_anomaly.cell(row=legend_row+3, column=1, value="• type_mismatch - Non-numeric in numeric column")
#                 ws_anomaly.cell(row=legend_row+4, column=1, value="• suspicious_value - Negative values, out-of-range, invalid IDs")
                
#                 ws_anomaly.cell(row=legend_row+6, column=1, value="Recommendation: Review flagged rows and correct data in source database.")
#                 ws_anomaly.cell(row=legend_row+6, column=1).font = Font(bold=True, color="991B1B")
                
#                 for col in range(1, 6):
#                     ws_anomaly.column_dimensions[chr(64 + col).width] = 25
#             else:
#                 ws_anomaly['A1'] = "✅ No data quality anomalies detected."
#                 ws_anomaly['A1'].font = Font(size=14, bold=True, color="059669")
            
#             mem = io.BytesIO()
#             wb.save(mem)
#             mem.seek(0)
#             return send_file(
#                 mem,
#                 mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
#                 as_attachment=True,
#                 download_name="uoh_results.xlsx"
#             )
#         except ImportError:
#             output = io.StringIO()
#             writer = csv.writer(output)
#             writer.writerow(columns)
#             writer.writerows([[row.get(col) for col in columns] for row in rows])
#             writer.writerow([])
#             for line in format_anomaly_report():
#                 writer.writerow([line])
#             mem = io.BytesIO(output.getvalue().encode("utf-8-sig"))
#             return send_file(mem, mimetype="text/csv",
#                              as_attachment=True, download_name="uoh_results.csv")

#     # ─── DOCX Export ─────────────────────────────────────────────
#     elif fmt == "docx":
#         try:
#             from docx import Document
#             from docx.shared import Pt, RGBColor, Inches
#             from docx.enum.text import WD_ALIGN_PARAGRAPH

#             document = Document()

#             title = document.add_heading("University of Haripur — Query Results", level=1)
#             title.alignment = WD_ALIGN_PARAGRAPH.CENTER

#             p = document.add_paragraph()
#             run = p.add_run(f"Question: {question}")
#             run.font.size = Pt(11)
#             run.font.bold = True

#             if sql:
#                 sql_p = document.add_paragraph()
#                 sql_run = sql_p.add_run(f"SQL: {sql}")
#                 sql_run.font.size = Pt(9)
#                 sql_run.font.color.rgb = RGBColor(0x3B, 0x6F, 0xD4)
#                 sql_run.font.italic = True

#             document.add_paragraph()

#             if columns:
#                 table = document.add_table(rows=1, cols=len(columns))
#                 table.style = "Light Grid Accent 1"
#                 hdr_cells = table.rows[0].cells
#                 for i, col in enumerate(columns):
#                     hdr_cells[i].text = str(col)
#                     hdr_cells[i].paragraphs[0].runs[0].font.bold = True

#                 for row in rows:
#                     row_cells = table.add_row().cells
#                     for i, col in enumerate(columns):
#                         val = row.get(col)
#                         row_cells[i].text = "" if val is None else str(val)

#             document.add_paragraph()

#             issues = data_quality.get("issues", [])
#             if issues:
#                 document.add_heading("Data Quality Anomaly Report", level=2)
                
#                 summary_p = document.add_paragraph()
#                 summary_p.add_run(f"Total anomalies detected: {data_quality.get('total_issues', 0)}").bold = True
#                 document.add_paragraph(f"Columns affected: {len(data_quality.get('by_column', {}))}")
#                 document.add_paragraph(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
#                 document.add_paragraph()
                
#                 anomaly_table = document.add_table(rows=1, cols=5)
#                 anomaly_table.style = "Light Grid Accent 1"
#                 hdr = anomaly_table.rows[0].cells
#                 headers = ["Row", "Column", "Issue Type", "Value", "Description"]
#                 for i, h in enumerate(headers):
#                     hdr[i].text = h
#                     hdr[i].paragraphs[0].runs[0].font.bold = True
                
#                 for iss in issues:
#                     row_cells = anomaly_table.add_row().cells
#                     row_cells[0].text = str(iss['row_index'] + 1)
#                     row_cells[1].text = iss['column']
#                     row_cells[2].text = iss['issue_type'].replace('_', ' ')
#                     row_cells[3].text = iss['value'] or 'NULL'
#                     row_cells[4].text = iss['detail']
                
#                 document.add_paragraph()
                
#                 document.add_paragraph("Legend:", style='List Bullet')
#                 document.add_paragraph("missing_value - NULL, empty, or whitespace-only", style='List Bullet')
#                 document.add_paragraph("placeholder_value - Sentinels (N/A, -, 000, unknown)", style='List Bullet')
#                 document.add_paragraph("type_mismatch - Non-numeric in numeric column", style='List Bullet')
#                 document.add_paragraph("suspicious_value - Negative values, out-of-range, invalid IDs", style='List Bullet')
                
#                 document.add_paragraph()
#                 rec_p = document.add_paragraph()
#                 rec_p.add_run("Recommendation: Review the flagged rows and correct the data in the source database.").bold = True
#             else:
#                 document.add_heading("Data Quality", level=2)
#                 document.add_paragraph("✅ No data quality anomalies detected.")

#             document.add_paragraph()
#             footer = document.add_paragraph(f"{len(rows)} row(s) returned · Generated by UOH NL2SQL Chatbot")
#             footer.alignment = WD_ALIGN_PARAGRAPH.CENTER

#             mem = io.BytesIO()
#             document.save(mem)
#             mem.seek(0)
#             return send_file(
#                 mem,
#                 mimetype="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
#                 as_attachment=True,
#                 download_name="uoh_results.docx"
#             )
#         except ImportError:
#             output = io.StringIO()
#             writer = csv.writer(output)
#             writer.writerow(columns)
#             writer.writerows([[row.get(col) for col in columns] for row in rows])
#             writer.writerow([])
#             for line in format_anomaly_report():
#                 writer.writerow([line])
#             mem = io.BytesIO(output.getvalue().encode("utf-8-sig"))
#             return send_file(mem, mimetype="text/csv",
#                              as_attachment=True, download_name="uoh_results.csv")

#     # ─── HTML Export ─────────────────────────────────────────────
#     elif fmt == "html":
#         thead = "".join(f"<th>{c}</th>" for c in columns)
#         tbody = "".join(
#             "<tr>" + "".join(f"<td>{row.get(col, '')}</td>" for col in columns) + "</tr>"
#             for row in rows
#         )
        
#         issues = data_quality.get("issues", [])
#         anomaly_html = ""
#         if issues:
#             anomaly_rows_html = "".join(
#                 f"<tr><td>{iss['row_index'] + 1}</td><td>{iss['column']}</td>"
#                 f"<td>{iss['issue_type'].replace('_', ' ')}</td>"
#                 f"<td>{iss['value'] or 'NULL'}</td><td>{iss['detail']}</td></tr>"
#                 for iss in issues
#             )
#             anomaly_html = f"""
#             <h2 style="color:#991b1b;">Data Quality Anomaly Report</h2>
#             <p><strong>Total anomalies:</strong> {data_quality.get('total_issues', 0)}</p>
#             <p><strong>Columns affected:</strong> {len(data_quality.get('by_column', {}))}</p>
#             <p><strong>Generated:</strong> {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</p>
#             <table border="1" cellpadding="5" style="border-collapse:collapse;width:100%;">
#                 <tr style="background:#dc2626;color:white;">
#                     <th>Row</th><th>Column</th><th>Issue Type</th><th>Value</th><th>Description</th>
#                 </tr>
#                 {anomaly_rows_html}
#             </table>
#             <h3>Legend:</h3>
#             <ul>
#                 <li><strong>missing_value</strong> - NULL, empty string, or whitespace-only value</li>
#                 <li><strong>placeholder_value</strong> - Sentinel/garbage values (N/A, -, 000, unknown, etc.)</li>
#                 <li><strong>type_mismatch</strong> - Non-numeric value in a column that is mostly numeric</li>
#                 <li><strong>suspicious_value</strong> - Negative values, out-of-range values, invalid IDs</li>
#             </ul>
#             <p><strong>Recommendation:</strong> Review the flagged rows and correct the data in the source database.</p>
#             """
#         else:
#             anomaly_html = "<p style='color:#059669;font-weight:bold;'>✅ No data quality anomalies detected.</p>"
        
#         html = f"""<!DOCTYPE html>
# <html lang="en">
# <head>
#     <meta charset="UTF-8">
#     <title>UOH Query Results</title>
#     <style>
#         body {{ font-family: Arial, sans-serif; margin: 40px; }}
#         table {{ border-collapse: collapse; width: 100%; margin: 10px 0; }}
#         th, td {{ border: 1px solid #ddd; padding: 8px; text-align: left; }}
#         th {{ background-color: #0d2055; color: white; }}
#         h1 {{ color: #0d2055; }}
#         .anomaly {{ background-color: #fef2f2; border-left: 4px solid #dc2626; padding: 10px; margin: 20px 0; }}
#         .anomaly h2 {{ color: #991b1b; }}
#     </style>
# </head>
# <body>
#     <h1>University of Haripur — Query Results</h1>
#     <p><strong>Question:</strong> {question}</p>
#     <p><strong>SQL:</strong> <code>{sql}</code></p>
#     <p><strong>Rows returned:</strong> {len(rows)}</p>
#     <table>
#         <thead><tr>{thead}</tr></thead>
#         <tbody>{tbody}</tbody>
#     </table>
#     <hr>
#     <div class="anomaly">
#         <h2>📊 Data Quality Report</h2>
#         {anomaly_html}
#     </div>
#     <p style="color:#666;font-size:12px;">Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</p>
# </body>
# </html>"""

#         mem = io.BytesIO(html.encode("utf-8"))
#         return send_file(mem, mimetype="text/html",
#                          as_attachment=True, download_name="uoh_results.html")

#     # ─── TXT Export ──────────────────────────────────────────────
#     elif fmt == "txt":
#         lines = [
#             "=" * 70,
#             "UNIVERSITY OF HARIPUR - QUERY RESULTS",
#             "=" * 70,
#             f"Question: {question}",
#             f"SQL: {sql}",
#             f"Rows returned: {len(rows)}",
#             "",
#             "\t".join(columns)
#         ]
#         for row in rows:
#             lines.append("\t".join(str(row.get(col, "")) for col in columns))
        
#         lines.append("")
#         for line in format_anomaly_report():
#             lines.append(line)
        
#         mem = io.BytesIO("\n".join(lines).encode("utf-8"))
#         return send_file(mem, mimetype="text/plain",
#                          as_attachment=True, download_name="uoh_results.txt")

#     # ─── PDF Export ──────────────────────────────────────────────
#     elif fmt == "pdf":
#         if not REPORTLAB_AVAILABLE:
#             return jsonify({"error": "PDF generation library not installed."}), 500

#         mem = io.BytesIO()
#         doc = SimpleDocTemplate(mem, pagesize=letter)
#         elements = []
#         styles = getSampleStyleSheet()

#         elements.append(Paragraph("University of Haripur — Query Results", styles['Heading1']))
#         elements.append(Paragraph(f"Question: {question}", styles['Normal']))
#         if sql:
#             elements.append(Paragraph(f"SQL: {sql}", styles['Normal']))
#         elements.append(Spacer(1, 12))

#         table_data = [columns]
#         for row in rows:
#             table_data.append([str(row.get(col, "")) for col in columns])

#         t = Table(table_data)
#         t.setStyle(TableStyle([
#             ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#0d2055')),
#             ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
#             ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
#             ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
#             ('FONTSIZE', (0, 0), (-1, 0), 10),
#             ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
#             ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#f8f9fa')),
#             ('GRID', (0, 0), (-1, -1), 1, colors.HexColor('#d4dbe8')),
#         ]))
#         elements.append(t)
#         elements.append(Spacer(1, 12))

#         issues = data_quality.get("issues", [])
#         if issues:
#             elements.append(Paragraph("Data Quality Anomaly Report", styles['Heading2']))
#             elements.append(Paragraph(f"Total anomalies detected: {data_quality.get('total_issues', 0)}", styles['Normal']))
#             elements.append(Paragraph(f"Columns affected: {len(data_quality.get('by_column', {}))}", styles['Normal']))
#             elements.append(Paragraph(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}", styles['Normal']))
#             elements.append(Spacer(1, 6))

#             anomaly_table_data = [["Row", "Column", "Issue Type", "Value", "Description"]]
#             for iss in issues:
#                 anomaly_table_data.append([
#                     str(iss['row_index'] + 1),
#                     iss['column'],
#                     iss['issue_type'].replace('_', ' '),
#                     iss['value'] or 'NULL',
#                     iss['detail']
#                 ])

#             at = Table(anomaly_table_data)
#             at.setStyle(TableStyle([
#                 ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#dc2626')),
#                 ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
#                 ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
#                 ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
#                 ('FONTSIZE', (0, 0), (-1, 0), 8),
#                 ('BOTTOMPADDING', (0, 0), (-1, 0), 6),
#                 ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#fef2f2')),
#                 ('GRID', (0, 0), (-1, -1), 1, colors.HexColor('#fecaca')),
#             ]))
#             elements.append(at)
#             elements.append(Spacer(1, 6))

#             elements.append(Paragraph("Legend:", styles['Normal']))
#             elements.append(Paragraph("• missing_value - NULL, empty, or whitespace-only", styles['Normal']))
#             elements.append(Paragraph("• placeholder_value - Sentinels (N/A, -, 000, unknown)", styles['Normal']))
#             elements.append(Paragraph("• type_mismatch - Non-numeric in numeric column", styles['Normal']))
#             elements.append(Paragraph("• suspicious_value - Negative values, out-of-range, invalid IDs", styles['Normal']))
#             elements.append(Spacer(1, 6))
#             elements.append(Paragraph("Recommendation: Review the flagged rows and correct the data in the source database.", styles['Normal']))
#         else:
#             elements.append(Paragraph("✅ No data quality anomalies detected.", styles['Normal']))

#         elements.append(Spacer(1, 12))
#         elements.append(Paragraph(f"{len(rows)} row(s) returned · Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}", styles['Normal']))

#         doc.build(elements)
#         mem.seek(0)

#         return send_file(mem, mimetype="application/pdf",
#                          as_attachment=True, download_name="uoh_results.pdf")

#     return jsonify({"error": f"Unsupported format: {fmt}"}), 400


# @app.route("/logo")
# def serve_logo():
#     """Serve the UOH logo image from the templates directory."""
#     templates_dir = os.path.join(app.root_path, 'templates')
#     for fname in ('logo.jpeg', 'logo.jpg', 'logo.png'):
#         if os.path.exists(os.path.join(templates_dir, fname)):
#             return send_from_directory(templates_dir, fname)
#     static_dir = os.path.join(app.root_path, 'static')
#     for fname in ('logo.jpeg', 'logo.jpg', 'logo.png'):
#         if os.path.exists(os.path.join(static_dir, fname)):
#             return send_from_directory(static_dir, fname)
#     return '', 404


# @app.route("/admin")
# def admin_panel():
#     return render_template("admin.html")


# if __name__ == "__main__":
#     app.run(debug=False, port=5000)
# from flask import Flask, render_template, request, jsonify, send_file, send_from_directory
# import csv
# import json
# import io
# import os
# import traceback
# from datetime import datetime
# from flask_limiter import Limiter
# from flask_limiter.util import get_remote_address
# import sys

# # ===== Fix: Ensure libraries are available =====
# try:
#     import reportlab
#     from reportlab.lib import colors
#     from reportlab.lib.pagesizes import A4, landscape
#     from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, Image, PageBreak
#     from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
#     from reportlab.lib.units import inch
#     from reportlab.lib.enums import TA_CENTER, TA_LEFT
#     REPORTLAB_AVAILABLE = True
# except ImportError:
#     REPORTLAB_AVAILABLE = False
#     print("WARNING: reportlab not installed. PDF export will not work.")

# try:
#     from docx import Document
#     from docx.shared import Pt, RGBColor, Inches
#     from docx.enum.text import WD_ALIGN_PARAGRAPH
#     from docx.oxml import OxmlElement
#     DOCX_AVAILABLE = True
# except ImportError:
#     DOCX_AVAILABLE = False
#     print("WARNING: python-docx not installed. Word export will not work.")

# try:
#     import openpyxl
#     from openpyxl.styles import PatternFill, Font, Alignment, Border, Side
#     from openpyxl.utils import get_column_letter
#     EXCEL_AVAILABLE = True
# except ImportError:
#     EXCEL_AVAILABLE = False
#     print("WARNING: openpyxl not installed. Excel export will not work.")

# from workflows.main_workflow import run_query
# from knowledge.admin_routes import admin_bp

# app = Flask(__name__)
# app.config['TEMPLATES_AUTO_RELOAD'] = True
# app.register_blueprint(admin_bp)

# def get_real_ip():
#     return request.headers.get('X-Forwarded-For', get_remote_address()).split(',')[0].strip()

# limiter = Limiter(
#     key_func=get_real_ip,
#     app=app,
#     default_limits=[]
# )

# @app.errorhandler(429)
# def ratelimit_handler(e):
#     return jsonify({
#         "success": False,
#         "error": "Too many requests. Please wait a moment before trying again."
#     }), 429

# @app.route("/")
# def index():
#     return render_template("index.html")

# @app.route("/query", methods=["POST"])
# @limiter.limit("10 per minute")
# def query():
#     try:
#         data = request.json or {}
#         question = data.get("question", "").strip()

#         if not question:
#             return jsonify({
#                 "success": False,
#                 "message": "Please enter a question."
#             }), 200

#         result = run_query(question)
#         return jsonify(result), 200

#     except Exception as e:
#         app.logger.error(f"Route /query crashed: {e}\n{traceback.format_exc()}")
#         return jsonify({
#             "success": False,
#             "message": "I encountered an issue retrieving that data. Please try rephrasing your question."
#         }), 200

# @app.route("/export", methods=["POST"])
# def export():
#     data = request.json or {}
#     fmt = data.get("format", "pdf")
#     columns = data.get("columns", [])
#     rows = data.get("rows", [])
#     question = data.get("question", "Query Results")
#     sql = data.get("sql", "")
#     data_quality = data.get("data_quality", {"total_issues": 0, "issues": [], "by_column": {}})
    
#     timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
#     filename_base = f"uoh_results_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    
#     # ==================== PDF EXPORT (Fixed) ====================
#     if fmt == "pdf":
#         if not REPORTLAB_AVAILABLE:
#             return jsonify({
#                 "error": "PDF library not installed. Run: pip install reportlab"
#             }), 500

#         try:
#             buffer = io.BytesIO()
#             doc = SimpleDocTemplate(
#                 buffer,
#                 pagesize=A4,
#                 rightMargin=50,
#                 leftMargin=50,
#                 topMargin=50,
#                 bottomMargin=50
#             )
            
#             elements = []
#             styles = getSampleStyleSheet()
            
#             # Custom styles
#             title_style = ParagraphStyle(
#                 'CustomTitle',
#                 parent=styles['Heading1'],
#                 fontSize=22,
#                 textColor=colors.HexColor('#0d2055'),
#                 alignment=TA_CENTER,
#                 spaceAfter=10,
#                 fontName='Helvetica-Bold'
#             )
            
#             subtitle_style = ParagraphStyle(
#                 'Subtitle',
#                 parent=styles['Normal'],
#                 fontSize=12,
#                 textColor=colors.HexColor('#666666'),
#                 alignment=TA_CENTER,
#                 spaceAfter=20,
#                 fontName='Helvetica'
#             )
            
#             heading_style = ParagraphStyle(
#                 'Heading',
#                 parent=styles['Heading2'],
#                 fontSize=14,
#                 textColor=colors.HexColor('#0d2055'),
#                 spaceAfter=10,
#                 fontName='Helvetica-Bold'
#             )
            
#             meta_style = ParagraphStyle(
#                 'Meta',
#                 parent=styles['Normal'],
#                 fontSize=9,
#                 textColor=colors.HexColor('#444444'),
#                 spaceAfter=4,
#                 fontName='Helvetica'
#             )
            
#             footer_style = ParagraphStyle(
#                 'Footer',
#                 parent=styles['Normal'],
#                 fontSize=8,
#                 textColor=colors.HexColor('#999999'),
#                 alignment=TA_CENTER,
#                 spaceBefore=20,
#                 fontName='Helvetica'
#             )
            
#             # Title
#             elements.append(Paragraph("University of Haripur", title_style))
#             elements.append(Paragraph("Query Results Report", subtitle_style))
#             elements.append(Spacer(1, 10))
            
#             # Meta
#             elements.append(Paragraph(f"<b>Generated On:</b> {timestamp}", meta_style))
#             elements.append(Paragraph(f"<b>Question:</b> {question}", meta_style))
#             if sql:
#                 sql_text = sql[:300] + ('...' if len(sql) > 300 else '')
#                 elements.append(Paragraph(f"<b>SQL Query:</b> <font color='#3B6FD4'>{sql_text}</font>", meta_style))
#             elements.append(Paragraph(f"<b>Total Records:</b> {len(rows)}", meta_style))
#             elements.append(Paragraph(f"<b>Total Columns:</b> {len(columns)}", meta_style))
#             elements.append(Spacer(1, 15))
            
#             # Data Table
#             if columns and rows:
#                 elements.append(Paragraph("Query Results", heading_style))
                
#                 table_data = []
#                 header_row = []
#                 for col in columns:
#                     header_row.append(f"<b>{col}</b>")
#                 table_data.append(header_row)
                
#                 for idx, row in enumerate(rows):
#                     row_data = []
#                     for col in columns:
#                         val = row.get(col, '')
#                         if val is None:
#                             val = ''
#                         row_data.append(str(val))
#                     table_data.append(row_data)
                
#                 col_widths = []
#                 for idx, col in enumerate(columns):
#                     max_len = len(col)
#                     for row in rows[:100]:
#                         val = str(row.get(col, ''))
#                         if len(val) > max_len:
#                             max_len = len(val)
#                     width = min(max(0.6, max_len * 0.08), 2.0) * inch
#                     col_widths.append(width)
                
#                 table = Table(table_data, colWidths=col_widths, repeatRows=1)
#                 table.setStyle(TableStyle([
#                     ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#0d2055')),
#                     ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
#                     ('ALIGN', (0, 0), (-1, 0), 'CENTER'),
#                     ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
#                     ('FONTSIZE', (0, 0), (-1, 0), 9),
#                     ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
#                     ('TOPPADDING', (0, 0), (-1, 0), 8),
#                     ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
#                     ('FONTSIZE', (0, 1), (-1, -1), 8),
#                     ('ALIGN', (0, 1), (-1, -1), 'LEFT'),
#                     ('BOTTOMPADDING', (0, 1), (-1, -1), 6),
#                     ('TOPPADDING', (0, 1), (-1, -1), 6),
#                     ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#d4dbe8')),
#                     ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#f8f9fa')),
#                     ('BACKGROUND', (0, 2), (-1, -1), colors.HexColor('#ffffff')),
#                 ]))
#                 elements.append(table)
            
#             # ===== DATA QUALITY REPORT =====
#             issues = data_quality.get("issues", [])
#             if issues:
#                 elements.append(Spacer(1, 20))
#                 elements.append(Paragraph("Data Quality Report", heading_style))
#                 elements.append(Paragraph(f"<b>Total Issues:</b> {data_quality.get('total_issues', 0)}", meta_style))
#                 elements.append(Spacer(1, 5))
                
#                 dq_data = [["Row", "Column", "Issue Type", "Value", "Description"]]
#                 for iss in issues[:50]:  # Limit to 50 issues
#                     dq_data.append([
#                         str(iss.get('row_index', 0) + 1),
#                         iss.get('column', ''),
#                         iss.get('issue_type', '').replace('_', ' ').title(),
#                         str(iss.get('value', 'NULL')),
#                         iss.get('detail', '')[:50] + ('...' if len(iss.get('detail', '')) > 50 else '')
#                     ])
                
#                 dq_table = Table(dq_data, colWidths=[0.6*inch, 1.0*inch, 1.2*inch, 1.0*inch, 2.0*inch])
#                 dq_table.setStyle(TableStyle([
#                     ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#DC2626')),
#                     ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
#                     ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
#                     ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
#                     ('FONTSIZE', (0, 0), (-1, 0), 8),
#                     ('BOTTOMPADDING', (0, 0), (-1, 0), 6),
#                     ('TOPPADDING', (0, 0), (-1, 0), 6),
#                     ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
#                     ('FONTSIZE', (0, 1), (-1, -1), 7),
#                     ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#fecaca')),
#                     ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#fef2f2')),
#                 ]))
#                 elements.append(dq_table)
#             else:
#                 elements.append(Spacer(1, 20))
#                 elements.append(Paragraph("✅ No data quality issues detected.", meta_style))
            
#             # Footer
#             elements.append(Spacer(1, 20))
#             elements.append(Paragraph(
#                 f"Generated by UOH NL2SQL Chatbot • {len(rows)} record(s) returned",
#                 footer_style
#             ))
#             elements.append(Paragraph(
#                 f"© {datetime.now().year} University of Haripur • All Rights Reserved",
#                 footer_style
#             ))
            
#             doc.build(elements)
#             buffer.seek(0)
            
#             return send_file(
#                 buffer,
#                 mimetype='application/pdf',
#                 as_attachment=True,
#                 download_name=f"{filename_base}.pdf"
#             )
            
#         except Exception as e:
#             app.logger.error(f"PDF error: {e}\n{traceback.format_exc()}")
#             return jsonify({"error": f"PDF generation failed: {str(e)}"}), 500

#     # ==================== WORD EXPORT (Fixed) ====================
#     elif fmt == "docx":
#         if not DOCX_AVAILABLE:
#             return jsonify({"error": "Word library not installed. Run: pip install python-docx"}), 500

#         try:
#             doc = Document()
            
#             # Title
#             title = doc.add_heading('University of Haripur', 0)
#             title.alignment = WD_ALIGN_PARAGRAPH.CENTER
#             title.runs[0].font.color.rgb = RGBColor(13, 32, 85)
            
#             subtitle = doc.add_heading('Query Results Report', 1)
#             subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER
            
#             # Meta
#             doc.add_paragraph()
#             p = doc.add_paragraph()
#             p.add_run('Generated On: ').bold = True
#             p.add_run(timestamp)
            
#             p = doc.add_paragraph()
#             p.add_run('Question: ').bold = True
#             p.add_run(question)
            
#             if sql:
#                 p = doc.add_paragraph()
#                 p.add_run('SQL Query: ').bold = True
#                 sql_run = p.add_run(sql)
#                 sql_run.font.color.rgb = RGBColor(59, 111, 212)
#                 sql_run.font.italic = True
            
#             p = doc.add_paragraph()
#             p.add_run('Total Records: ').bold = True
#             p.add_run(str(len(rows)))
            
#             p = doc.add_paragraph()
#             p.add_run('Total Columns: ').bold = True
#             p.add_run(str(len(columns)))
            
#             doc.add_paragraph()
            
#             # Data Table
#             if columns and rows:
#                 doc.add_heading('Results', level=2)
#                 table = doc.add_table(rows=1, cols=len(columns))
#                 table.style = 'Table Grid'
                
#                 # Headers
#                 hdr_cells = table.rows[0].cells
#                 for i, col in enumerate(columns):
#                     hdr_cells[i].text = str(col)
#                     hdr_cells[i].paragraphs[0].runs[0].font.bold = True
#                     hdr_cells[i].paragraphs[0].runs[0].font.color.rgb = RGBColor(255, 255, 255)
#                     shading = OxmlElement('w:shd')
#                     shading.set('{http://schemas.openxmlformats.org/wordprocessingml/2006/main}val', 'solid')
#                     shading.set('{http://schemas.openxmlformats.org/wordprocessingml/2006/main}color', 'auto')
#                     shading.set('{http://schemas.openxmlformats.org/wordprocessingml/2006/main}fill', '0D2055')
#                     hdr_cells[i]._tc.get_or_add_tcPr().append(shading)
                
#                 for row in rows:
#                     row_cells = table.add_row().cells
#                     for i, col in enumerate(columns):
#                         val = row.get(col, '')
#                         row_cells[i].text = "" if val is None else str(val)
            
#             # ===== DATA QUALITY REPORT =====
#             issues = data_quality.get("issues", [])
#             if issues:
#                 doc.add_paragraph()
#                 doc.add_heading('Data Quality Report', level=2)
                
#                 p = doc.add_paragraph()
#                 p.add_run(f'Total Issues: {data_quality.get("total_issues", 0)}').bold = True
                
#                 dq_table = doc.add_table(rows=1, cols=5)
#                 dq_table.style = 'Light Shading Accent 1'
#                 headers = ["Row", "Column", "Issue Type", "Value", "Description"]
#                 hdr = dq_table.rows[0].cells
#                 for i, h in enumerate(headers):
#                     hdr[i].text = h
#                     hdr[i].paragraphs[0].runs[0].font.bold = True
                
#                 for iss in issues[:50]:
#                     row_cells = dq_table.add_row().cells
#                     row_cells[0].text = str(iss.get('row_index', 0) + 1)
#                     row_cells[1].text = iss.get('column', '')
#                     row_cells[2].text = iss.get('issue_type', '').replace('_', ' ').title()
#                     row_cells[3].text = str(iss.get('value', 'NULL'))
#                     row_cells[4].text = iss.get('detail', '')
#             else:
#                 doc.add_paragraph()
#                 doc.add_heading('Data Quality', level=2)
#                 doc.add_paragraph('✅ No data quality issues detected.')
            
#             # Footer
#             doc.add_paragraph()
#             footer = doc.add_paragraph()
#             footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
#             footer.add_run(f"Generated by UOH NL2SQL Chatbot • {len(rows)} record(s) returned").font.size = Pt(8)
#             footer.add_run().add_break()
#             footer.add_run(f"© {datetime.now().year} University of Haripur").font.size = Pt(8)
            
#             mem = io.BytesIO()
#             doc.save(mem)
#             mem.seek(0)
            
#             return send_file(
#                 mem,
#                 mimetype="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
#                 as_attachment=True,
#                 download_name=f"{filename_base}.docx"
#             )
            
#         except Exception as e:
#             app.logger.error(f"Word error: {e}\n{traceback.format_exc()}")
#             return jsonify({"error": f"Word generation failed: {str(e)}"}), 500

#     # ==================== EXCEL EXPORT (Fixed) ====================
#     elif fmt == "excel":
#         if not EXCEL_AVAILABLE:
#             return jsonify({"error": "Excel library not installed. Run: pip install openpyxl"}), 500

#         try:
#             wb = openpyxl.Workbook()
            
#             # ===== Sheet 1: Data =====
#             ws_data = wb.active
#             ws_data.title = "Results"
            
#             # Title
#             ws_data.merge_cells(start_row=1, start_column=1, end_row=1, end_column=max(len(columns), 1))
#             title_cell = ws_data.cell(row=1, column=1, value="University of Haripur - Query Results Report")
#             title_cell.font = Font(size=16, bold=True, color="0D2055")
#             title_cell.alignment = Alignment(horizontal="center")
            
#             # Meta
#             ws_data.merge_cells(start_row=2, start_column=1, end_row=2, end_column=max(len(columns), 1))
#             meta_cell = ws_data.cell(row=2, column=1, value=f"Generated: {timestamp} | Records: {len(rows)} | Columns: {len(columns)}")
#             meta_cell.font = Font(size=9, color="666666", italic=True)
#             meta_cell.alignment = Alignment(horizontal="center")
            
#             # Headers
#             header_fill = PatternFill(start_color="0D2055", end_color="0D2055", fill_type="solid")
#             header_font = Font(color="FFFFFF", bold=True, size=11)
#             border = Border(
#                 left=Side(style='thin', color='CCCCCC'),
#                 right=Side(style='thin', color='CCCCCC'),
#                 top=Side(style='thin', color='CCCCCC'),
#                 bottom=Side(style='thin', color='CCCCCC')
#             )
            
#             for col_idx, col_name in enumerate(columns, 1):
#                 cell = ws_data.cell(row=4, column=col_idx, value=col_name)
#                 cell.fill = header_fill
#                 cell.font = header_font
#                 cell.alignment = Alignment(horizontal="center", vertical="center")
#                 cell.border = border
            
#             # Data
#             for row_idx, row_data in enumerate(rows, 5):
#                 for col_idx, col_name in enumerate(columns, 1):
#                     value = row_data.get(col_name, '')
#                     cell = ws_data.cell(row=row_idx, column=col_idx, value=value)
#                     cell.alignment = Alignment(horizontal="left", vertical="center")
#                     cell.border = border
            
#             # Auto-width
#             for col_idx, col_name in enumerate(columns, 1):
#                 max_length = len(col_name)
#                 column_letter = get_column_letter(col_idx)
#                 for row_idx in range(5, len(rows) + 5):
#                     cell_value = ws_data.cell(row=row_idx, column=col_idx).value
#                     if cell_value:
#                         max_length = max(max_length, len(str(cell_value)))
#                 adjusted_width = min(max_length + 2, 50)
#                 ws_data.column_dimensions[column_letter].width = adjusted_width
            
#             # Freeze panes
#             ws_data.freeze_panes = 'A5'
            
#             # ===== Sheet 2: Data Quality =====
#             issues = data_quality.get("issues", [])
#             ws_dq = wb.create_sheet("Data Quality")
            
#             if issues:
#                 ws_dq['A1'] = "DATA QUALITY REPORT"
#                 ws_dq['A1'].font = Font(size=16, bold=True, color="991B1B")
#                 ws_dq.merge_cells('A1:E1')
                
#                 ws_dq['A2'] = f"Total Issues: {data_quality.get('total_issues', 0)}"
#                 ws_dq['A2'].font = Font(size=12, bold=True)
#                 ws_dq['A3'] = f"Generated: {timestamp}"
                
#                 headers = ["Row", "Column", "Issue Type", "Value", "Description"]
#                 for col_idx, header in enumerate(headers, 1):
#                     cell = ws_dq.cell(row=5, column=col_idx, value=header)
#                     cell.font = Font(bold=True, color="FFFFFF")
#                     cell.fill = PatternFill(start_color="DC2626", end_color="DC2626", fill_type="solid")
#                     cell.alignment = Alignment(horizontal="center")
                
#                 for idx, iss in enumerate(issues[:100], 6):
#                     ws_dq.cell(row=idx, column=1, value=iss.get('row_index', 0) + 1)
#                     ws_dq.cell(row=idx, column=2, value=iss.get('column', ''))
#                     ws_dq.cell(row=idx, column=3, value=iss.get('issue_type', '').replace('_', ' ').title())
#                     ws_dq.cell(row=idx, column=4, value=str(iss.get('value', 'NULL')))
#                     ws_dq.cell(row=idx, column=5, value=iss.get('detail', ''))
                
#                 for col in range(1, 6):
#                     ws_dq.column_dimensions[get_column_letter(col)].width = 25
#             else:
#                 ws_dq['A1'] = "✅ No data quality issues detected."
#                 ws_dq['A1'].font = Font(size=14, bold=True, color="059669")
            
#             # ===== Sheet 3: Summary =====
#             ws_summary = wb.create_sheet("Summary")
#             ws_summary['A1'] = "REPORT SUMMARY"
#             ws_summary['A1'].font = Font(size=14, bold=True, color="0D2055")
#             ws_summary['A3'] = "Metric"
#             ws_summary['B3'] = "Value"
#             ws_summary['A3'].font = Font(bold=True)
#             ws_summary['B3'].font = Font(bold=True)
            
#             summary_data = [
#                 ("Generated On", timestamp),
#                 ("Question", question[:100] + ('...' if len(question) > 100 else '')),
#                 ("Total Records", len(rows)),
#                 ("Total Columns", len(columns)),
#                 ("Data Quality Issues", data_quality.get('total_issues', 0)),
#                 ("Columns Affected", len(data_quality.get('by_column', {})))
#             ]
            
#             for idx, (key, value) in enumerate(summary_data, 4):
#                 ws_summary.cell(row=idx, column=1, value=key)
#                 ws_summary.cell(row=idx, column=2, value=value)
            
#             ws_summary.column_dimensions['A'].width = 25
#             ws_summary.column_dimensions['B'].width = 50
            
#             # Footer on data sheet
#             footer_row = len(rows) + 6
#             ws_data.merge_cells(start_row=footer_row, start_column=1, end_row=footer_row, end_column=max(len(columns), 1))
#             footer_cell = ws_data.cell(row=footer_row, column=1, value=f"Generated by UOH NL2SQL Chatbot • © {datetime.now().year} University of Haripur")
#             footer_cell.font = Font(size=8, color="999999")
#             footer_cell.alignment = Alignment(horizontal="center")
            
#             mem = io.BytesIO()
#             wb.save(mem)
#             mem.seek(0)
            
#             return send_file(
#                 mem,
#                 mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
#                 as_attachment=True,
#                 download_name=f"{filename_base}.xlsx"
#             )
            
#         except Exception as e:
#             app.logger.error(f"Excel error: {e}\n{traceback.format_exc()}")
#             return jsonify({"error": f"Excel generation failed: {str(e)}"}), 500

#     # ==================== CSV EXPORT ====================
#     elif fmt == "csv":
#         output = io.StringIO()
#         writer = csv.writer(output)
        
#         writer.writerow(["University of Haripur - Query Results Report"])
#         writer.writerow([f"Generated: {timestamp}"])
#         writer.writerow([f"Question: {question}"])
#         if sql:
#             writer.writerow([f"SQL: {sql}"])
#         writer.writerow([f"Total Records: {len(rows)}"])
#         writer.writerow([])
#         writer.writerow(columns)
#         writer.writerows([[row.get(col, '') for col in columns] for row in rows])
        
#         # Data Quality
#         issues = data_quality.get("issues", [])
#         writer.writerow([])
#         writer.writerow(["DATA QUALITY REPORT"])
#         writer.writerow([f"Total Issues: {data_quality.get('total_issues', 0)}"])
#         if issues:
#             writer.writerow(["Row", "Column", "Issue Type", "Value", "Description"])
#             for iss in issues:
#                 writer.writerow([
#                     iss.get('row_index', 0) + 1,
#                     iss.get('column', ''),
#                     iss.get('issue_type', '').replace('_', ' ').title(),
#                     iss.get('value', 'NULL'),
#                     iss.get('detail', '')
#                 ])
#         else:
#             writer.writerow(["✅ No data quality issues detected."])
        
#         writer.writerow([])
#         writer.writerow([f"Generated by UOH NL2SQL Chatbot • {datetime.now().year} University of Haripur"])
        
#         mem = io.BytesIO(output.getvalue().encode("utf-8-sig"))
#         return send_file(
#             mem,
#             mimetype="text/csv",
#             as_attachment=True,
#             download_name=f"{filename_base}.csv"
#         )

#     # ==================== HTML EXPORT ====================
#     elif fmt == "html":
#         thead = "".join(f"<th>{c}</th>" for c in columns)
#         tbody = "".join(
#             "<tr>" + "".join(f"<td>{row.get(col, '')}</td>" for col in columns) + "</tr>"
#             for row in rows
#         )
        
#         issues = data_quality.get("issues", [])
#         dq_html = ""
#         if issues:
#             dq_rows = "".join(
#                 f"<tr><td>{iss.get('row_index', 0) + 1}</td><td>{iss.get('column', '')}</td>"
#                 f"<td>{iss.get('issue_type', '').replace('_', ' ').title()}</td>"
#                 f"<td>{iss.get('value', 'NULL')}</td><td>{iss.get('detail', '')}</td></tr>"
#                 for iss in issues[:100]
#             )
#             dq_html = f"""
#             <h2 style="color:#991b1b;">Data Quality Report</h2>
#             <p><strong>Total Issues:</strong> {data_quality.get('total_issues', 0)}</p>
#             <table>
#                 <thead><tr style="background:#DC2626;color:white;">
#                     <th>Row</th><th>Column</th><th>Issue Type</th><th>Value</th><th>Description</th>
#                 </tr></thead>
#                 <tbody>{dq_rows}</tbody>
#             </table>
#             """
#         else:
#             dq_html = "<p style='color:#059669;font-weight:bold;'>✅ No data quality issues detected.</p>"
        
#         html = f"""<!DOCTYPE html>
# <html>
# <head>
#     <meta charset="UTF-8">
#     <title>UOH Query Results</title>
#     <style>
#         body {{ font-family: Arial, sans-serif; margin: 40px; background: #f8f9fa; }}
#         .container {{ max-width: 1200px; margin: 0 auto; background: white; padding: 30px; border-radius: 8px; box-shadow: 0 2px 10px rgba(0,0,0,0.1); }}
#         .header {{ text-align: center; border-bottom: 3px solid #0d2055; padding-bottom: 20px; }}
#         .header h1 {{ color: #0d2055; margin: 0; }}
#         .header h2 {{ color: #666; margin: 5px 0 0; font-weight: normal; }}
#         .meta {{ background: #f0f4ff; padding: 15px; border-radius: 6px; margin: 20px 0; border-left: 4px solid #0d2055; }}
#         .meta p {{ margin: 5px 0; }}
#         .stats {{ display: flex; gap: 20px; margin: 20px 0; flex-wrap: wrap; }}
#         .stat-box {{ background: #f8f9fa; padding: 15px 25px; border-radius: 6px; flex: 1; min-width: 100px; text-align: center; border: 1px solid #e9ecef; }}
#         .stat-box .number {{ font-size: 24px; font-weight: bold; color: #0d2055; }}
#         .stat-box .label {{ font-size: 12px; color: #6c757d; }}
#         table {{ width: 100%; border-collapse: collapse; margin: 20px 0; }}
#         th {{ background: #0d2055; color: white; padding: 12px; text-align: left; }}
#         td {{ padding: 10px; border-bottom: 1px solid #e9ecef; }}
#         tr:nth-child(even) {{ background: #f8f9fa; }}
#         .footer {{ text-align: center; margin-top: 30px; padding-top: 20px; border-top: 1px solid #e9ecef; color: #999; font-size: 12px; }}
#         .dq-section {{ background: #fef2f2; padding: 20px; border-radius: 8px; margin: 20px 0; border-left: 4px solid #DC2626; }}
#     </style>
# </head>
# <body>
#     <div class="container">
#         <div class="header">
#             <h1>University of Haripur</h1>
#             <h2>Query Results Report</h2>
#         </div>
        
#         <div class="meta">
#             <p><strong>Generated On:</strong> {timestamp}</p>
#             <p><strong>Question:</strong> {question}</p>
#             {f'<p><strong>SQL Query:</strong> <span style="color:#3B6FD4;font-style:italic;">{sql}</span></p>' if sql else ''}
#         </div>
        
#         <div class="stats">
#             <div class="stat-box"><div class="number">{len(rows)}</div><div class="label">Records</div></div>
#             <div class="stat-box"><div class="number">{len(columns)}</div><div class="label">Columns</div></div>
#             <div class="stat-box"><div class="number">{len(columns) * len(rows)}</div><div class="label">Data Points</div></div>
#             <div class="stat-box"><div class="number">{data_quality.get('total_issues', 0)}</div><div class="label">Data Quality Issues</div></div>
#         </div>
        
#         <h3>Results</h3>
#         <table><thead><tr>{thead}</tr></thead><tbody>{tbody}</tbody></table>
        
#         <div class="dq-section">
#             {dq_html}
#         </div>
        
#         <div class="footer">
#             <p>Generated by UOH NL2SQL Chatbot • {len(rows)} record(s) returned</p>
#             <p>© {datetime.now().year} University of Haripur</p>
#         </div>
#     </div>
# </body>
# </html>"""
        
#         mem = io.BytesIO(html.encode("utf-8"))
#         return send_file(
#             mem,
#             mimetype="text/html",
#             as_attachment=True,
#             download_name=f"{filename_base}.html"
#         )

#     # ==================== JSON EXPORT ====================
#     elif fmt == "json":
#         export_data = {
#             "metadata": {
#                 "generated": timestamp,
#                 "question": question,
#                 "sql": sql,
#                 "record_count": len(rows),
#                 "column_count": len(columns)
#             },
#             "columns": columns,
#             "data": rows,
#             "data_quality": data_quality,
#             "footer": {
#                 "generated_by": "UOH NL2SQL Chatbot",
#                 "year": datetime.now().year,
#                 "university": "University of Haripur"
#             }
#         }
#         mem = io.BytesIO(json.dumps(export_data, indent=2, ensure_ascii=False).encode("utf-8"))
#         return send_file(
#             mem,
#             mimetype="application/json",
#             as_attachment=True,
#             download_name=f"{filename_base}.json"
#         )

#     # ==================== TXT EXPORT ====================
#     elif fmt == "txt":
#         lines = [
#             "=" * 80,
#             "UNIVERSITY OF HARIPUR - QUERY RESULTS REPORT",
#             "=" * 80,
#             f"Generated: {timestamp}",
#             f"Question: {question}",
#             f"SQL: {sql}" if sql else "",
#             f"Total Records: {len(rows)}",
#             f"Total Columns: {len(columns)}",
#             "",
#             "-" * 80,
#             "\t".join(columns),
#             "-" * 80
#         ]
#         for row in rows:
#             lines.append("\t".join(str(row.get(col, '')) for col in columns))
        
#         # Data Quality
#         issues = data_quality.get("issues", [])
#         lines.extend([
#             "",
#             "=" * 80,
#             "DATA QUALITY REPORT",
#             "=" * 80,
#             f"Total Issues: {data_quality.get('total_issues', 0)}"
#         ])
#         if issues:
#             lines.append("Row\tColumn\tIssue Type\tValue\tDescription")
#             for iss in issues:
#                 lines.append(
#                     f"{iss.get('row_index', 0) + 1}\t"
#                     f"{iss.get('column', '')}\t"
#                     f"{iss.get('issue_type', '').replace('_', ' ').title()}\t"
#                     f"{iss.get('value', 'NULL')}\t"
#                     f"{iss.get('detail', '')}"
#                 )
#         else:
#             lines.append("✅ No data quality issues detected.")
        
#         lines.extend([
#             "",
#             f"Generated by UOH NL2SQL Chatbot • {len(rows)} record(s) returned",
#             f"© {datetime.now().year} University of Haripur"
#         ])
        
#         mem = io.BytesIO("\n".join(lines).encode("utf-8"))
#         return send_file(
#             mem,
#             mimetype="text/plain",
#             as_attachment=True,
#             download_name=f"{filename_base}.txt"
#         )

#     return jsonify({"error": f"Unsupported format: {fmt}"}), 400


# @app.route("/logo")
# def serve_logo():
#     templates_dir = os.path.join(app.root_path, 'templates')
#     for fname in ('logo.jpeg', 'logo.jpg', 'logo.png'):
#         if os.path.exists(os.path.join(templates_dir, fname)):
#             return send_from_directory(templates_dir, fname)
#     static_dir = os.path.join(app.root_path, 'static')
#     for fname in ('logo.jpeg', 'logo.jpg', 'logo.png'):
#         if os.path.exists(os.path.join(static_dir, fname)):
#             return send_from_directory(static_dir, fname)
#     return '', 404


# @app.route("/admin")
# def admin_panel():
#     return render_template("admin.html")


# if __name__ == "__main__":
#     app.run(debug=False, port=5000)
from flask import Flask, render_template, request, jsonify, send_file, send_from_directory
import csv
import json
import io
import os
import traceback
from datetime import datetime
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
import sys

# ===== Fix: Ensure libraries are available =====
try:
    import reportlab
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, Image, PageBreak
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.units import inch
    from reportlab.lib.enums import TA_CENTER, TA_LEFT
    REPORTLAB_AVAILABLE = True
except ImportError:
    REPORTLAB_AVAILABLE = False
    print("WARNING: reportlab not installed. PDF export will not work.")

try:
    from docx import Document
    from docx.shared import Pt, RGBColor, Inches
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.oxml import OxmlElement
    DOCX_AVAILABLE = True
except ImportError:
    DOCX_AVAILABLE = False
    print("WARNING: python-docx not installed. Word export will not work.")

try:
    import openpyxl
    from openpyxl.styles import PatternFill, Font, Alignment, Border, Side
    from openpyxl.utils import get_column_letter
    EXCEL_AVAILABLE = True
except ImportError:
    EXCEL_AVAILABLE = False
    print("WARNING: openpyxl not installed. Excel export will not work.")

from workflows.main_workflow import run_query
from knowledge.admin_routes import admin_bp

app = Flask(__name__)
app.config['TEMPLATES_AUTO_RELOAD'] = True
app.register_blueprint(admin_bp)

def get_real_ip():
    return request.headers.get('X-Forwarded-For', get_remote_address()).split(',')[0].strip()

limiter = Limiter(
    key_func=get_real_ip,
    app=app,
    default_limits=[]
)

@app.errorhandler(429)
def ratelimit_handler(e):
    return jsonify({
        "success": False,
        "error": "Too many requests. Please wait a moment before trying again."
    }), 429

@app.route("/")
def index():
    return render_template("index.html")


# ============================================================
# /query ROUTE - MODIFIED TO HANDLE NEW DATA QUALITY FORMAT
# ============================================================
@app.route("/query", methods=["POST"])
@limiter.limit("10 per minute")
def query():
    try:
        data = request.json or {}
        question = data.get("question", "").strip()

        if not question:
            return jsonify({
                "success": False,
                "message": "Please enter a question."
            }), 200

        result = run_query(question)
        
        # ✅ Ensure data_quality is included with new format
        if "data_quality" not in result:
            result["data_quality"] = {
                "total_issues": 0,
                "issue_breakdown": {},
                "affected_rows": {},
                "by_column": {},
                "summary": "No data quality issues detected.",
                "total_rows": 0
            }
        else:
            # Ensure all required keys exist in new format
            dq = result["data_quality"]
            if "issue_breakdown" not in dq:
                dq["issue_breakdown"] = {}
            if "affected_rows" not in dq:
                dq["affected_rows"] = {}
            if "by_column" not in dq:
                dq["by_column"] = {}
            if "summary" not in dq:
                # Generate summary from issue breakdown if available
                if dq.get("issue_breakdown"):
                    total = dq.get("total_issues", 0)
                    parts = [f"{count} {itype.replace('_', ' ')}" for itype, count in dq["issue_breakdown"].items()]
                    dq["summary"] = f"Found {total} issue(s): " + ", ".join(parts) + "."
                else:
                    dq["summary"] = "No data quality issues detected."
            if "total_rows" not in dq:
                # Get rows from result
                payload = result.get("data", {})
                rows = payload.get("rows", [])
                dq["total_rows"] = len(rows)
            if "total_issues" not in dq:
                dq["total_issues"] = sum(dq.get("issue_breakdown", {}).values())
        
        return jsonify(result), 200

    except Exception as e:
        app.logger.error(f"Route /query crashed: {e}\n{traceback.format_exc()}")
        return jsonify({
            "success": False,
            "message": "I encountered an issue retrieving that data. Please try rephrasing your question."
        }), 200


# ============================================================
# /export ROUTE - UPDATED FOR NEW DATA QUALITY FORMAT
# ============================================================
@app.route("/export", methods=["POST"])
def export():
    data = request.json or {}
    fmt = data.get("format", "pdf")
    columns = data.get("columns", [])
    rows = data.get("rows", [])
    question = data.get("question", "Query Results")
    sql = data.get("sql", "")
    data_quality = data.get("data_quality", {})
    
    # Normalize data_quality - handle both old and new format
    # If old format has "issues" array, convert to summary format for display
    if "issues" in data_quality and isinstance(data_quality["issues"], list):
        # Old format - convert to summary for display
        old_issues = data_quality.get("issues", [])
        issue_breakdown = {}
        affected_rows = {}
        by_column = {}
        
        for iss in old_issues:
            issue_type = iss.get("issue_type", "unknown")
            issue_breakdown[issue_type] = issue_breakdown.get(issue_type, 0) + 1
            row_idx = iss.get("row_index", 0)
            if issue_type not in affected_rows:
                affected_rows[issue_type] = []
            affected_rows[issue_type].append(row_idx)
            col = iss.get("column", "")
            by_column[col] = by_column.get(col, 0) + 1
        
        # Remove duplicates from affected_rows
        for key in affected_rows:
            affected_rows[key] = list(set(affected_rows[key]))
        
        data_quality = {
            "total_issues": len(old_issues),
            "issue_breakdown": issue_breakdown,
            "affected_rows": affected_rows,
            "by_column": by_column,
            "summary": f"Found {len(old_issues)} data quality issue(s).",
            "total_rows": len(rows)
        }
    
    timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    filename_base = f"uoh_results_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    
    # ==================== PDF EXPORT ====================
    if fmt == "pdf":
        if not REPORTLAB_AVAILABLE:
            return jsonify({
                "error": "PDF library not installed. Run: pip install reportlab"
            }), 500

        try:
            buffer = io.BytesIO()
            doc = SimpleDocTemplate(
                buffer,
                pagesize=A4,
                rightMargin=50,
                leftMargin=50,
                topMargin=50,
                bottomMargin=50
            )
            
            elements = []
            styles = getSampleStyleSheet()
            
            # Custom styles
            title_style = ParagraphStyle(
                'CustomTitle',
                parent=styles['Heading1'],
                fontSize=22,
                textColor=colors.HexColor('#0d2055'),
                alignment=TA_CENTER,
                spaceAfter=10,
                fontName='Helvetica-Bold'
            )
            
            subtitle_style = ParagraphStyle(
                'Subtitle',
                parent=styles['Normal'],
                fontSize=12,
                textColor=colors.HexColor('#666666'),
                alignment=TA_CENTER,
                spaceAfter=20,
                fontName='Helvetica'
            )
            
            heading_style = ParagraphStyle(
                'Heading',
                parent=styles['Heading2'],
                fontSize=14,
                textColor=colors.HexColor('#0d2055'),
                spaceAfter=10,
                fontName='Helvetica-Bold'
            )
            
            meta_style = ParagraphStyle(
                'Meta',
                parent=styles['Normal'],
                fontSize=9,
                textColor=colors.HexColor('#444444'),
                spaceAfter=4,
                fontName='Helvetica'
            )
            
            footer_style = ParagraphStyle(
                'Footer',
                parent=styles['Normal'],
                fontSize=8,
                textColor=colors.HexColor('#999999'),
                alignment=TA_CENTER,
                spaceBefore=20,
                fontName='Helvetica'
            )
            
            # Title
            elements.append(Paragraph("University of Haripur", title_style))
            elements.append(Paragraph("Query Results Report", subtitle_style))
            elements.append(Spacer(1, 10))
            
            # Meta
            elements.append(Paragraph(f"<b>Generated On:</b> {timestamp}", meta_style))
            elements.append(Paragraph(f"<b>Question:</b> {question}", meta_style))
            if sql:
                sql_text = sql[:300] + ('...' if len(sql) > 300 else '')
                elements.append(Paragraph(f"<b>SQL Query:</b> <font color='#3B6FD4'>{sql_text}</font>", meta_style))
            elements.append(Paragraph(f"<b>Total Records:</b> {len(rows)}", meta_style))
            elements.append(Paragraph(f"<b>Total Columns:</b> {len(columns)}", meta_style))
            elements.append(Spacer(1, 15))
            
            # Data Table
            if columns and rows:
                elements.append(Paragraph("Query Results", heading_style))
                
                table_data = []
                header_row = []
                for col in columns:
                    header_row.append(f"<b>{col}</b>")
                table_data.append(header_row)
                
                for idx, row in enumerate(rows):
                    row_data = []
                    for col in columns:
                        val = row.get(col, '')
                        if val is None:
                            val = ''
                        row_data.append(str(val))
                    table_data.append(row_data)
                
                col_widths = []
                for idx, col in enumerate(columns):
                    max_len = len(col)
                    for row in rows[:100]:
                        val = str(row.get(col, ''))
                        if len(val) > max_len:
                            max_len = len(val)
                    width = min(max(0.6, max_len * 0.08), 2.0) * inch
                    col_widths.append(width)
                
                table = Table(table_data, colWidths=col_widths, repeatRows=1)
                table.setStyle(TableStyle([
                    ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#0d2055')),
                    ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                    ('ALIGN', (0, 0), (-1, 0), 'CENTER'),
                    ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                    ('FONTSIZE', (0, 0), (-1, 0), 9),
                    ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
                    ('TOPPADDING', (0, 0), (-1, 0), 8),
                    ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
                    ('FONTSIZE', (0, 1), (-1, -1), 8),
                    ('ALIGN', (0, 1), (-1, -1), 'LEFT'),
                    ('BOTTOMPADDING', (0, 1), (-1, -1), 6),
                    ('TOPPADDING', (0, 1), (-1, -1), 6),
                    ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#d4dbe8')),
                    ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#f8f9fa')),
                    ('BACKGROUND', (0, 2), (-1, -1), colors.HexColor('#ffffff')),
                ]))
                elements.append(table)
            
            # ===== DATA QUALITY SUMMARY (NEW FORMAT) =====
            total_issues = data_quality.get('total_issues', 0)
            if total_issues > 0:
                elements.append(Spacer(1, 20))
                elements.append(Paragraph("Data Quality Report", heading_style))
                
                # Summary text
                summary = data_quality.get('summary', f'Found {total_issues} data quality issue(s).')
                elements.append(Paragraph(f"<b>Summary:</b> {summary}", meta_style))
                elements.append(Spacer(1, 5))
                
                # Issue breakdown
                breakdown = data_quality.get('issue_breakdown', {})
                if breakdown:
                    elements.append(Paragraph("<b>Issue Breakdown:</b>", meta_style))
                    for issue_type, count in breakdown.items():
                        if count > 0:
                            label = issue_type.replace('_', ' ').title()
                            elements.append(Paragraph(f"• {label}: {count}", meta_style))
                
                # Affected columns
                by_column = data_quality.get('by_column', {})
                if by_column:
                    elements.append(Paragraph("<b>Affected Columns:</b>", meta_style))
                    # Sort by count descending
                    sorted_cols = sorted(by_column.items(), key=lambda x: x[1], reverse=True)
                    for col, count in sorted_cols[:10]:  # Limit to 10 columns
                        elements.append(Paragraph(f"• {col}: {count} issue(s)", meta_style))
            else:
                elements.append(Spacer(1, 20))
                elements.append(Paragraph("✅ No data quality issues detected.", meta_style))
            
            # Footer
            elements.append(Spacer(1, 20))
            elements.append(Paragraph(
                f"Generated by UOH NL2SQL Chatbot • {len(rows)} record(s) returned",
                footer_style
            ))
            elements.append(Paragraph(
                f"© {datetime.now().year} University of Haripur • All Rights Reserved",
                footer_style
            ))
            
            doc.build(elements)
            buffer.seek(0)
            
            return send_file(
                buffer,
                mimetype='application/pdf',
                as_attachment=True,
                download_name=f"{filename_base}.pdf"
            )
            
        except Exception as e:
            app.logger.error(f"PDF error: {e}\n{traceback.format_exc()}")
            return jsonify({"error": f"PDF generation failed: {str(e)}"}), 500

    # ==================== WORD EXPORT ====================
    elif fmt == "docx":
        if not DOCX_AVAILABLE:
            return jsonify({"error": "Word library not installed. Run: pip install python-docx"}), 500

        try:
            doc = Document()
            
            # Title
            title = doc.add_heading('University of Haripur', 0)
            title.alignment = WD_ALIGN_PARAGRAPH.CENTER
            title.runs[0].font.color.rgb = RGBColor(13, 32, 85)
            
            subtitle = doc.add_heading('Query Results Report', 1)
            subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER
            
            # Meta
            doc.add_paragraph()
            p = doc.add_paragraph()
            p.add_run('Generated On: ').bold = True
            p.add_run(timestamp)
            
            p = doc.add_paragraph()
            p.add_run('Question: ').bold = True
            p.add_run(question)
            
            if sql:
                p = doc.add_paragraph()
                p.add_run('SQL Query: ').bold = True
                sql_run = p.add_run(sql)
                sql_run.font.color.rgb = RGBColor(59, 111, 212)
                sql_run.font.italic = True
            
            p = doc.add_paragraph()
            p.add_run('Total Records: ').bold = True
            p.add_run(str(len(rows)))
            
            p = doc.add_paragraph()
            p.add_run('Total Columns: ').bold = True
            p.add_run(str(len(columns)))
            
            doc.add_paragraph()
            
            # Data Table
            if columns and rows:
                doc.add_heading('Results', level=2)
                table = doc.add_table(rows=1, cols=len(columns))
                table.style = 'Table Grid'
                
                # Headers
                hdr_cells = table.rows[0].cells
                for i, col in enumerate(columns):
                    hdr_cells[i].text = str(col)
                    hdr_cells[i].paragraphs[0].runs[0].font.bold = True
                    hdr_cells[i].paragraphs[0].runs[0].font.color.rgb = RGBColor(255, 255, 255)
                    shading = OxmlElement('w:shd')
                    shading.set('{http://schemas.openxmlformats.org/wordprocessingml/2006/main}val', 'solid')
                    shading.set('{http://schemas.openxmlformats.org/wordprocessingml/2006/main}color', 'auto')
                    shading.set('{http://schemas.openxmlformats.org/wordprocessingml/2006/main}fill', '0D2055')
                    hdr_cells[i]._tc.get_or_add_tcPr().append(shading)
                
                for row in rows:
                    row_cells = table.add_row().cells
                    for i, col in enumerate(columns):
                        val = row.get(col, '')
                        row_cells[i].text = "" if val is None else str(val)
            
            # ===== DATA QUALITY SUMMARY (NEW FORMAT) =====
            total_issues = data_quality.get('total_issues', 0)
            if total_issues > 0:
                doc.add_paragraph()
                doc.add_heading('Data Quality Report', level=2)
                
                p = doc.add_paragraph()
                p.add_run('Summary: ').bold = True
                p.add_run(data_quality.get('summary', f'Found {total_issues} data quality issue(s).'))
                
                # Issue breakdown
                breakdown = data_quality.get('issue_breakdown', {})
                if breakdown:
                    doc.add_paragraph()
                    p = doc.add_paragraph()
                    p.add_run('Issue Breakdown:').bold = True
                    for issue_type, count in breakdown.items():
                        if count > 0:
                            doc.add_paragraph(f'• {issue_type.replace("_", " ").title()}: {count}', style='List Bullet')
                
                # Affected columns
                by_column = data_quality.get('by_column', {})
                if by_column:
                    doc.add_paragraph()
                    p = doc.add_paragraph()
                    p.add_run('Affected Columns:').bold = True
                    sorted_cols = sorted(by_column.items(), key=lambda x: x[1], reverse=True)
                    for col, count in sorted_cols[:10]:
                        doc.add_paragraph(f'• {col}: {count} issue(s)', style='List Bullet')
            else:
                doc.add_paragraph()
                doc.add_heading('Data Quality', level=2)
                doc.add_paragraph('✅ No data quality issues detected.')
            
            # Footer
            doc.add_paragraph()
            footer = doc.add_paragraph()
            footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
            footer.add_run(f"Generated by UOH NL2SQL Chatbot • {len(rows)} record(s) returned").font.size = Pt(8)
            footer.add_run().add_break()
            footer.add_run(f"© {datetime.now().year} University of Haripur").font.size = Pt(8)
            
            mem = io.BytesIO()
            doc.save(mem)
            mem.seek(0)
            
            return send_file(
                mem,
                mimetype="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                as_attachment=True,
                download_name=f"{filename_base}.docx"
            )
            
        except Exception as e:
            app.logger.error(f"Word error: {e}\n{traceback.format_exc()}")
            return jsonify({"error": f"Word generation failed: {str(e)}"}), 500

    # ==================== EXCEL EXPORT ====================
    elif fmt == "excel":
        if not EXCEL_AVAILABLE:
            return jsonify({"error": "Excel library not installed. Run: pip install openpyxl"}), 500

        try:
            wb = openpyxl.Workbook()
            
            # ===== Sheet 1: Data =====
            ws_data = wb.active
            ws_data.title = "Results"
            
            # Title
            ws_data.merge_cells(start_row=1, start_column=1, end_row=1, end_column=max(len(columns), 1))
            title_cell = ws_data.cell(row=1, column=1, value="University of Haripur - Query Results Report")
            title_cell.font = Font(size=16, bold=True, color="0D2055")
            title_cell.alignment = Alignment(horizontal="center")
            
            # Meta
            ws_data.merge_cells(start_row=2, start_column=1, end_row=2, end_column=max(len(columns), 1))
            meta_cell = ws_data.cell(row=2, column=1, value=f"Generated: {timestamp} | Records: {len(rows)} | Columns: {len(columns)}")
            meta_cell.font = Font(size=9, color="666666", italic=True)
            meta_cell.alignment = Alignment(horizontal="center")
            
            # Headers
            header_fill = PatternFill(start_color="0D2055", end_color="0D2055", fill_type="solid")
            header_font = Font(color="FFFFFF", bold=True, size=11)
            border = Border(
                left=Side(style='thin', color='CCCCCC'),
                right=Side(style='thin', color='CCCCCC'),
                top=Side(style='thin', color='CCCCCC'),
                bottom=Side(style='thin', color='CCCCCC')
            )
            
            for col_idx, col_name in enumerate(columns, 1):
                cell = ws_data.cell(row=4, column=col_idx, value=col_name)
                cell.fill = header_fill
                cell.font = header_font
                cell.alignment = Alignment(horizontal="center", vertical="center")
                cell.border = border
            
            # Data
            for row_idx, row_data in enumerate(rows, 5):
                for col_idx, col_name in enumerate(columns, 1):
                    value = row_data.get(col_name, '')
                    cell = ws_data.cell(row=row_idx, column=col_idx, value=value)
                    cell.alignment = Alignment(horizontal="left", vertical="center")
                    cell.border = border
            
            # Auto-width
            for col_idx, col_name in enumerate(columns, 1):
                max_length = len(col_name)
                column_letter = get_column_letter(col_idx)
                for row_idx in range(5, len(rows) + 5):
                    cell_value = ws_data.cell(row=row_idx, column=col_idx).value
                    if cell_value:
                        max_length = max(max_length, len(str(cell_value)))
                adjusted_width = min(max_length + 2, 50)
                ws_data.column_dimensions[column_letter].width = adjusted_width
            
            # Freeze panes
            ws_data.freeze_panes = 'A5'
            
            # ===== Sheet 2: Data Quality Summary =====
            ws_dq = wb.create_sheet("Data Quality")
            total_issues = data_quality.get('total_issues', 0)
            
            if total_issues > 0:
                ws_dq['A1'] = "DATA QUALITY REPORT"
                ws_dq['A1'].font = Font(size=16, bold=True, color="991B1B")
                ws_dq.merge_cells('A1:D1')
                
                ws_dq['A2'] = f"Total Issues: {total_issues}"
                ws_dq['A2'].font = Font(size=12, bold=True)
                ws_dq['A3'] = f"Generated: {timestamp}"
                
                # Summary
                ws_dq['A5'] = "Summary"
                ws_dq['A5'].font = Font(bold=True)
                ws_dq['B5'] = data_quality.get('summary', f'Found {total_issues} data quality issue(s).')
                ws_dq.merge_cells('B5:D5')
                
                # Issue Breakdown
                row_num = 7
                ws_dq.cell(row=row_num, column=1, value="ISSUE BREAKDOWN").font = Font(bold=True, size=12)
                row_num += 1
                
                breakdown = data_quality.get('issue_breakdown', {})
                if breakdown:
                    ws_dq.cell(row=row_num, column=1, value="Issue Type").font = Font(bold=True)
                    ws_dq.cell(row=row_num, column=2, value="Count").font = Font(bold=True)
                    row_num += 1
                    for issue_type, count in breakdown.items():
                        if count > 0:
                            ws_dq.cell(row=row_num, column=1, value=issue_type.replace('_', ' ').title())
                            ws_dq.cell(row=row_num, column=2, value=count)
                            row_num += 1
                
                row_num += 1
                
                # Affected Columns
                ws_dq.cell(row=row_num, column=1, value="AFFECTED COLUMNS").font = Font(bold=True, size=12)
                row_num += 1
                
                by_column = data_quality.get('by_column', {})
                if by_column:
                    ws_dq.cell(row=row_num, column=1, value="Column").font = Font(bold=True)
                    ws_dq.cell(row=row_num, column=2, value="Issue Count").font = Font(bold=True)
                    row_num += 1
                    sorted_cols = sorted(by_column.items(), key=lambda x: x[1], reverse=True)
                    for col, count in sorted_cols[:20]:
                        ws_dq.cell(row=row_num, column=1, value=col)
                        ws_dq.cell(row=row_num, column=2, value=count)
                        row_num += 1
                
                # Auto-width
                for col in range(1, 5):
                    ws_dq.column_dimensions[get_column_letter(col)].width = 30
            else:
                ws_dq['A1'] = "✅ No data quality issues detected."
                ws_dq['A1'].font = Font(size=14, bold=True, color="059669")
            
            # ===== Sheet 3: Summary =====
            ws_summary = wb.create_sheet("Summary")
            ws_summary['A1'] = "REPORT SUMMARY"
            ws_summary['A1'].font = Font(size=14, bold=True, color="0D2055")
            ws_summary['A3'] = "Metric"
            ws_summary['B3'] = "Value"
            ws_summary['A3'].font = Font(bold=True)
            ws_summary['B3'].font = Font(bold=True)
            
            summary_data = [
                ("Generated On", timestamp),
                ("Question", question[:100] + ('...' if len(question) > 100 else '')),
                ("Total Records", len(rows)),
                ("Total Columns", len(columns)),
                ("Data Quality Issues", total_issues),
                ("Columns Affected", len(data_quality.get('by_column', {})))
            ]
            
            for idx, (key, value) in enumerate(summary_data, 4):
                ws_summary.cell(row=idx, column=1, value=key)
                ws_summary.cell(row=idx, column=2, value=value)
            
            ws_summary.column_dimensions['A'].width = 25
            ws_summary.column_dimensions['B'].width = 50
            
            # Footer on data sheet
            footer_row = len(rows) + 6
            ws_data.merge_cells(start_row=footer_row, start_column=1, end_row=footer_row, end_column=max(len(columns), 1))
            footer_cell = ws_data.cell(row=footer_row, column=1, value=f"Generated by UOH NL2SQL Chatbot • © {datetime.now().year} University of Haripur")
            footer_cell.font = Font(size=8, color="999999")
            footer_cell.alignment = Alignment(horizontal="center")
            
            mem = io.BytesIO()
            wb.save(mem)
            mem.seek(0)
            
            return send_file(
                mem,
                mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                as_attachment=True,
                download_name=f"{filename_base}.xlsx"
            )
            
        except Exception as e:
            app.logger.error(f"Excel error: {e}\n{traceback.format_exc()}")
            return jsonify({"error": f"Excel generation failed: {str(e)}"}), 500

    # ==================== CSV EXPORT ====================
    elif fmt == "csv":
        output = io.StringIO()
        writer = csv.writer(output)
        
        writer.writerow(["University of Haripur - Query Results Report"])
        writer.writerow([f"Generated: {timestamp}"])
        writer.writerow([f"Question: {question}"])
        if sql:
            writer.writerow([f"SQL: {sql}"])
        writer.writerow([f"Total Records: {len(rows)}"])
        writer.writerow([])
        writer.writerow(columns)
        writer.writerows([[row.get(col, '') for col in columns] for row in rows])
        
        # Data Quality Summary
        total_issues = data_quality.get('total_issues', 0)
        writer.writerow([])
        writer.writerow(["DATA QUALITY REPORT"])
        writer.writerow([f"Total Issues: {total_issues}"])
        writer.writerow([f"Summary: {data_quality.get('summary', 'No issues detected.')}"])
        
        breakdown = data_quality.get('issue_breakdown', {})
        if breakdown:
            writer.writerow([])
            writer.writerow(["Issue Breakdown"])
            writer.writerow(["Issue Type", "Count"])
            for issue_type, count in breakdown.items():
                if count > 0:
                    writer.writerow([issue_type.replace('_', ' ').title(), count])
        
        by_column = data_quality.get('by_column', {})
        if by_column:
            writer.writerow([])
            writer.writerow(["Affected Columns"])
            writer.writerow(["Column", "Issue Count"])
            sorted_cols = sorted(by_column.items(), key=lambda x: x[1], reverse=True)
            for col, count in sorted_cols[:20]:
                writer.writerow([col, count])
        
        if total_issues == 0:
            writer.writerow(["✅ No data quality issues detected."])
        
        writer.writerow([])
        writer.writerow([f"Generated by UOH NL2SQL Chatbot • {datetime.now().year} University of Haripur"])
        
        mem = io.BytesIO(output.getvalue().encode("utf-8-sig"))
        return send_file(
            mem,
            mimetype="text/csv",
            as_attachment=True,
            download_name=f"{filename_base}.csv"
        )

    # ==================== HTML EXPORT ====================
    elif fmt == "html":
        thead = "".join(f"<th>{c}</th>" for c in columns)
        tbody = "".join(
            "<tr>" + "".join(f"<td>{row.get(col, '')}</td>" for col in columns) + "</tr>"
            for row in rows
        )
        
        total_issues = data_quality.get('total_issues', 0)
        dq_html = ""
        if total_issues > 0:
            summary = data_quality.get('summary', f'Found {total_issues} data quality issue(s).')
            breakdown = data_quality.get('issue_breakdown', {})
            
            breakdown_html = ""
            for issue_type, count in breakdown.items():
                if count > 0:
                    breakdown_html += f"<li><strong>{issue_type.replace('_', ' ').title()}:</strong> {count}</li>"
            
            by_column = data_quality.get('by_column', {})
            columns_html = ""
            if by_column:
                sorted_cols = sorted(by_column.items(), key=lambda x: x[1], reverse=True)
                for col, count in sorted_cols[:10]:
                    columns_html += f"<li><strong>{col}:</strong> {count} issue(s)</li>"
            
            dq_html = f"""
            <h2 style="color:#991b1b;">Data Quality Report</h2>
            <p><strong>Total Issues:</strong> {total_issues}</p>
            <p><strong>Summary:</strong> {summary}</p>
            <h3>Issue Breakdown</h3>
            <ul>{breakdown_html}</ul>
            <h3>Affected Columns</h3>
            <ul>{columns_html}</ul>
            """
        else:
            dq_html = "<p style='color:#059669;font-weight:bold;'>✅ No data quality issues detected.</p>"
        
        html_content = f"""<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <title>UOH Query Results</title>
    <style>
        body {{ font-family: Arial, sans-serif; margin: 40px; background: #f8f9fa; }}
        .container {{ max-width: 1200px; margin: 0 auto; background: white; padding: 30px; border-radius: 8px; box-shadow: 0 2px 10px rgba(0,0,0,0.1); }}
        .header {{ text-align: center; border-bottom: 3px solid #0d2055; padding-bottom: 20px; }}
        .header h1 {{ color: #0d2055; margin: 0; }}
        .header h2 {{ color: #666; margin: 5px 0 0; font-weight: normal; }}
        .meta {{ background: #f0f4ff; padding: 15px; border-radius: 6px; margin: 20px 0; border-left: 4px solid #0d2055; }}
        .meta p {{ margin: 5px 0; }}
        .stats {{ display: flex; gap: 20px; margin: 20px 0; flex-wrap: wrap; }}
        .stat-box {{ background: #f8f9fa; padding: 15px 25px; border-radius: 6px; flex: 1; min-width: 100px; text-align: center; border: 1px solid #e9ecef; }}
        .stat-box .number {{ font-size: 24px; font-weight: bold; color: #0d2055; }}
        .stat-box .label {{ font-size: 12px; color: #6c757d; }}
        table {{ width: 100%; border-collapse: collapse; margin: 20px 0; }}
        th {{ background: #0d2055; color: white; padding: 12px; text-align: left; }}
        td {{ padding: 10px; border-bottom: 1px solid #e9ecef; }}
        tr:nth-child(even) {{ background: #f8f9fa; }}
        .footer {{ text-align: center; margin-top: 30px; padding-top: 20px; border-top: 1px solid #e9ecef; color: #999; font-size: 12px; }}
        .dq-section {{ background: #fef2f2; padding: 20px; border-radius: 8px; margin: 20px 0; border-left: 4px solid #DC2626; }}
        .dq-section ul {{ list-style: none; padding-left: 0; }}
        .dq-section ul li {{ padding: 2px 0; }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>University of Haripur</h1>
            <h2>Query Results Report</h2>
        </div>
        
        <div class="meta">
            <p><strong>Generated On:</strong> {timestamp}</p>
            <p><strong>Question:</strong> {question}</p>
            {f'<p><strong>SQL Query:</strong> <span style="color:#3B6FD4;font-style:italic;">{sql}</span></p>' if sql else ''}
        </div>
        
        <div class="stats">
            <div class="stat-box"><div class="number">{len(rows)}</div><div class="label">Records</div></div>
            <div class="stat-box"><div class="number">{len(columns)}</div><div class="label">Columns</div></div>
            <div class="stat-box"><div class="number">{len(columns) * len(rows)}</div><div class="label">Data Points</div></div>
            <div class="stat-box"><div class="number">{total_issues}</div><div class="label">Data Quality Issues</div></div>
        </div>
        
        <h3>Results</h3>
        <table><thead><tr>{thead}</tr></thead><tbody>{tbody}</tbody></table>
        
        <div class="dq-section">
            {dq_html}
        </div>
        
        <div class="footer">
            <p>Generated by UOH NL2SQL Chatbot • {len(rows)} record(s) returned</p>
            <p>© {datetime.now().year} University of Haripur</p>
        </div>
    </div>
</body>
</html>"""
        
        mem = io.BytesIO(html_content.encode("utf-8"))
        return send_file(
            mem,
            mimetype="text/html",
            as_attachment=True,
            download_name=f"{filename_base}.html"
        )

    # ==================== JSON EXPORT ====================
    elif fmt == "json":
        export_data = {
            "metadata": {
                "generated": timestamp,
                "question": question,
                "sql": sql,
                "record_count": len(rows),
                "column_count": len(columns)
            },
            "columns": columns,
            "data": rows,
            "data_quality": data_quality,
            "footer": {
                "generated_by": "UOH NL2SQL Chatbot",
                "year": datetime.now().year,
                "university": "University of Haripur"
            }
        }
        mem = io.BytesIO(json.dumps(export_data, indent=2, ensure_ascii=False).encode("utf-8"))
        return send_file(
            mem,
            mimetype="application/json",
            as_attachment=True,
            download_name=f"{filename_base}.json"
        )

    # ==================== TXT EXPORT ====================
    elif fmt == "txt":
        lines = [
            "=" * 80,
            "UNIVERSITY OF HARIPUR - QUERY RESULTS REPORT",
            "=" * 80,
            f"Generated: {timestamp}",
            f"Question: {question}",
            f"SQL: {sql}" if sql else "",
            f"Total Records: {len(rows)}",
            f"Total Columns: {len(columns)}",
            "",
            "-" * 80,
            "\t".join(columns),
            "-" * 80
        ]
        for row in rows:
            lines.append("\t".join(str(row.get(col, '')) for col in columns))
        
        # Data Quality Summary
        total_issues = data_quality.get('total_issues', 0)
        lines.extend([
            "",
            "=" * 80,
            "DATA QUALITY REPORT",
            "=" * 80,
            f"Total Issues: {total_issues}",
            f"Summary: {data_quality.get('summary', 'No issues detected.')}"
        ])
        
        breakdown = data_quality.get('issue_breakdown', {})
        if breakdown:
            lines.append("")
            lines.append("Issue Breakdown:")
            for issue_type, count in breakdown.items():
                if count > 0:
                    lines.append(f"  • {issue_type.replace('_', ' ').title()}: {count}")
        
        by_column = data_quality.get('by_column', {})
        if by_column:
            lines.append("")
            lines.append("Affected Columns:")
            sorted_cols = sorted(by_column.items(), key=lambda x: x[1], reverse=True)
            for col, count in sorted_cols[:20]:
                lines.append(f"  • {col}: {count} issue(s)")
        
        if total_issues == 0:
            lines.append("✅ No data quality issues detected.")
        
        lines.extend([
            "",
            f"Generated by UOH NL2SQL Chatbot • {len(rows)} record(s) returned",
            f"© {datetime.now().year} University of Haripur"
        ])
        
        mem = io.BytesIO("\n".join(lines).encode("utf-8"))
        return send_file(
            mem,
            mimetype="text/plain",
            as_attachment=True,
            download_name=f"{filename_base}.txt"
        )

    return jsonify({"error": f"Unsupported format: {fmt}"}), 400


@app.route("/logo")
def serve_logo():
    templates_dir = os.path.join(app.root_path, 'templates')
    for fname in ('logo.jpeg', 'logo.jpg', 'logo.png'):
        if os.path.exists(os.path.join(templates_dir, fname)):
            return send_from_directory(templates_dir, fname)
    static_dir = os.path.join(app.root_path, 'static')
    for fname in ('logo.jpeg', 'logo.jpg', 'logo.png'):
        if os.path.exists(os.path.join(static_dir, fname)):
            return send_from_directory(static_dir, fname)
    return '', 404


@app.route("/admin")
def admin_panel():
    return render_template("admin.html")


if __name__ == "__main__":
    app.run(debug=False, port=5000)