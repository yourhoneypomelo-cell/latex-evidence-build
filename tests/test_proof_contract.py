import unittest
from pathlib import Path
import sys

from demo import SKILL
sys.path.insert(0,str(SKILL/'scripts'))
from proof_contract import inspect


class TestProofContract(unittest.TestCase):
    def test_source_id_and_displayed_commas(self):
        request = 'Give the IDs. Make the list comma-separated without spaces.'
        records = {'trials.csv':'ID,p\nZa,0.2\nZb,0.7\n'}
        target = r'$Z_{a}$ and \texttt{Zb}. \begin{tabular}{ll} L & $X,Y,Z$ \\ \end{tabular}'
        self.assertEqual(len(inspect(request, target, records)), 2)
        compact = target.replace(r'$Z_{a}$', r'\texttt{Za}').replace('$X,Y,Z$', r'\texttt{X,Y,Z}')
        self.assertFalse(inspect(request, compact, records))
        self.assertFalse(inspect('Describe the expression.', target, records))
        self.assertFalse(inspect(request, r'Here is the formula $B_{a}$.', records))

    def test_numeric_functions_require_complete_operands_and_an_explicit_angle_unit(self):
        for math in (r'v=\sqrt{2.8\times10^{-3}}=0.0529', r'v=10\log_{10}(3)=4.77',
                     r'\operatorname{atan2}(2,1)=63.4^{\circ}', r'\sqrt{2}=1.51'):
            with self.subTest(math=math):
                self.assertEqual(len(inspect('', '$'+math+'$', {})), 1)
        for math in (r'\sqrt{2.25}=1.5', r'\sqrt{0}=0', r'10\log_{10}(100)=20',
                     r'\operatorname{atan2}(1,-1)=135^{\circ}', r'\operatorname{atan2}(0,0)=0^\circ',
                     r'\operatorname{atan2}(2,1)=1.11', r'\sqrt{2}\approx1.41',
                     r'1+\sqrt{4}=3', r'\sqrt{4}=3-1', r'\sqrt{x}=1.41', r'\log_{10}(0)=2'):
            with self.subTest(math=math):
                self.assertEqual(inspect('', '$'+math+'$', {}), [])

    def test_extracts_only_the_typeset_line_after_a_width_warning(self):
        from proof_contract import typeset_line_findings
        log = ("Preamble mentions other/data.csv\n"
               "Overfull \\hbox (20.7pt too wide) in paragraph at lines 1--2\n"
               "[]\\T1/lmtt/m/n/10 sensory/choices.csv with sensory/key.csv\n"
               "Another paragraph contains unrelated/text.csv\n"
               "Overfull \\hbox (3pt too wide) in alignment at lines 8--9\n"
               "[]a+b+c[]\n")
        notes = typeset_line_findings(log)
        self.assertEqual(len(notes),2)
        self.assertIn('sensory/choices.csv',notes[0])
        self.assertIn(r'\path',notes[0])
        self.assertNotIn('unrelated',str(notes))
        self.assertNotIn(r'\path',notes[1])
        self.assertEqual(typeset_line_findings('Underfull \\hbox\nother/data.csv'),[])

    def test_verbatim_rows_and_ambient_witness_names(self):
        request='Print both original code-point sequences each on its own line in a native verbatim block.'
        sources={'text/record.tsv':'witness\tcodepoints\nA\tU+00F1\nB\tU+006E U+0303\n'}
        correct='Witnesses A and B:\n\\begin{verbatim}\nU+00F1\nU+006E U+0303\n\\end{verbatim}'
        self.assertEqual(inspect(request,correct,sources),[])
        self.assertEqual(len(inspect(request,correct.replace('U+00F1','A: U+00F1'),sources)),1)

    def test_native_quote_live_label_and_actual_compiler(self):
        request='Cite eq:flux. Put the literal sentence inside a native quote.'
        fake='\\begin{verbatim}\n\\label{eq:flux}\\eqref{eq:flux}\n\\end{verbatim}\n% \\begin{quote}\n'
        self.assertEqual(len(inspect(request,fake,{})),3)
        correct=r'\begin{quote}A short finding.\end{quote} See \eqref{eq:flux}. \begin{equation} f=a \label{eq:flux}\end{equation}'
        self.assertEqual(inspect(request,correct,{}),[])
        notes=inspect(request,correct,{},['Overfull horizontal box: 6 pt'])
        self.assertEqual(len(notes),2)

    def test_conditional_table_marker_is_an_actual_cell(self):
        request = 'Make a table. Print out after elimination.'
        table = r'\begin{tabular}{lr} Round & Live \\ A & -- \\ \end{tabular} The word out.'
        self.assertTrue(inspect(request, table, {}))
        self.assertFalse(inspect(request, table.replace('--', r'\texttt{out}'), {}))
        self.assertFalse(inspect('Make a table. Print totals for each sensor.', table, {}))

    def test_repeated_longtable_head_label(self):
        from proof_contract import longtable_label_findings
        def table(head):
            return '\\begin{longtable}{ll}\n' + head + '\nA & 1 \\\\\n\\end{longtable}'
        bad = [table('\\caption{Rows.}\\label{tab:x}\\\\\nID & N \\\\\n\\endhead'),
               table('\\caption{First.}\\\\\n\\endfirsthead\n\\caption[]{More.}\\label{tab:x}\\\\\n\\endhead'),
               table('ID & N \\\\\n\\endhead\n\\multicolumn{2}{r}{Next}\\label{tab:x}\\\\\n\\endfoot')]
        good = [table('\\caption{Rows.}\\label{tab:x}\\\\\nID & N \\\\\n\\endfirsthead\n'
                      '\\caption[]{Rows (continued).}\\\\\nID & N \\\\\n\\endhead'),
                table('\\caption{Rows.}\\label{tab:x}\\\\\nID & N \\\\\n\\endfirsthead\nID & N \\\\\n\\endhead\n'
                      '\\multicolumn{2}{r}{End}\\label{tab:end}\\\\\n\\endlastfoot'),
                table('ID & N \\\\\n\\endhead') + '\\label{tab:x}',
                '\\begin{verbatim}\n' + bad[0] + '\n\\end{verbatim}',
                '% ' + bad[0].replace('\n', '\n% '),
                '\\begin{table}\\caption{T}\\label{tab:x}\\endhead\\end{table}']
        for text in bad:
            with self.subTest(text=text):
                self.assertEqual(len(list(longtable_label_findings(text))), 1)
                self.assertTrue(inspect('', text, {}))
        for text in good:
            with self.subTest(text=text):
                self.assertEqual(list(longtable_label_findings(text)), [])

    def test_false_exact_equality_in_math_only(self):
        self.assertTrue(inspect('Report the speed.', r'With $v=-40/3=-13.33$ rpm.', {}))
        self.assertTrue(inspect('Report the speed.', r'\[v=\frac{-40}{3}=-13.33\]', {}))
        for body in (r'$v=3/4=0.75$', r'$v=-40/3\approx-13.33$',
                     r'\begin{verbatim}$v=-40/3=-13.33$\end{verbatim}',
                     r'$v=1+3/4=1.75$', r'$v=4/3=2-2/3$'):
            with self.subTest(body=body):
                self.assertFalse(inspect('Report the speed.', body, {}))

    def test_table_comment_swallowing_row_terminator(self):
        bad = "\\begin{tabular}{ll}\nA & 1 % source row 2 \\\\\nB & 2 \\\\\n\\end{tabular}\n"
        good = "\\begin{tabular}{ll}\nA & 1 \\\\ % source row 2\nB & 2 \\\\\n\\end{tabular}\n"
        verb = "\\begin{verbatim}\n\\begin{tabular}{ll}\nA & 1 % row \\\\\n\\end{tabular}\n\\end{verbatim}\n"
        self.assertEqual(len(inspect('', bad, {})), 1)
        self.assertEqual(inspect('', good, {}), [])
        self.assertEqual(inspect('', verb, {}), [])

    def test_landscape_environment_and_table_footnote_checks(self):
        self.assertTrue(inspect('', r'\begin{lscape}x\end{lscape}', {}))
        self.assertTrue(inspect('', r'\begin{pdflscape}x\end{pdflscape}', {}))
        self.assertEqual(inspect('', r'\begin{landscape}x\end{landscape}', {}), [])
        bad_fn = r'\begin{tabular}{ll} A & B\footnote{note} \\ \end{tabular}'
        good_fn = r'\begin{tabular}{ll} A & B\footnotemark \\ \end{tabular}\footnotetext{note}'
        good_mp = r'\begin{tabular}{ll}\begin{minipage}{3cm}A\footnote{ok}\end{minipage} & B \\ \end{tabular}'
        bad_lt_head = '\\begin{longtable}{ll}\n\\caption{T\\footnote{bad}}\\\\\n\\endfirsthead\nA & 1\\\\\n\\end{longtable}'
        good_lt_row = '\\begin{longtable}{ll}\n\\caption{T}\\\\\n\\endfirsthead\nA & 1\\footnote{ok}\\\\\n\\end{longtable}'
        self.assertEqual(len(inspect('', bad_fn, {})), 1)
        self.assertEqual(inspect('', good_fn, {}), [])
        self.assertEqual(inspect('', good_mp, {}), [])
        self.assertEqual(len(inspect('', bad_lt_head, {})), 1)
        self.assertEqual(inspect('', good_lt_row, {}), [])

    def test_two_column_float_placement_and_unwrapped_tabular_panels(self):
        self.assertTrue(inspect('', r'\begin{table*}[h]x\end{table*}', {}))
        self.assertTrue(inspect('', r'\begin{figure*}[b]x\end{figure*}', {}))
        self.assertEqual(inspect('', r'\begin{table*}[t]x\end{table*}', {}), [])
        bad_panel = (
            r'\begin{figure}[t]\begin{tabular}{cc}'
            r'\includegraphics[width=0.45\linewidth]{a.png} & \includegraphics[width=0.45\linewidth]{b.png} \\'
            r'(a) Very long unwrapped panel caption describing the entire sensor response curve & '
            r'(b) Second long panel caption describing the comparison curve \\'
            r'\end{tabular}\end{figure}'
        )
        good_panel = (
            r'\begin{figure}[t]\begin{minipage}[b]{0.47\linewidth}\includegraphics[width=\linewidth]{a.png}'
            r'(a) Caption one.\end{minipage}\hfill\begin{minipage}[b]{0.47\linewidth}'
            r'\includegraphics[width=\linewidth]{b.png}(b) Caption two.\end{minipage}\end{figure}'
        )
        self.assertTrue(inspect('', bad_panel, {}))
        self.assertEqual(inspect('', good_panel, {}), [])

    def test_duplicate_heading_and_math_macro_prose_project_checks(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'sections').mkdir()
            (root / 'main.tex').write_text(
                "\\documentclass{article}\n"
                "\\newcommand{\\Tref}{T_{\\mathrm{ref}}}\n"
                "\\begin{document}\n"
                "\\section{Results}\n"
                "\\input{sections/results}\n"
                "\\end{document}\n",
                encoding='utf-8',
            )
            target = root / 'sections/results.tex'
            bad = "\\section{Results}\nAt \\Tref the gauge reads 10.2 mm.\n"
            target.write_text(bad, encoding='utf-8')
            findings = inspect('', bad, {}, project=root, target=target)
            self.assertTrue(any('Duplicate' in f and 'Results' in f for f in findings), findings)
            self.assertTrue(any(r'\Tref' in f and 'math mode' in f for f in findings), findings)
            good = "At \\(\\Tref\\) the gauge reads 10.2 mm.\n"
            target.write_text(good, encoding='utf-8')
            self.assertEqual(inspect('', good, {}, project=root, target=target), [])
            # Project-wide live callout: \ref in main.tex satisfies callout for \label in included file
            (root / 'main.tex').write_text(
                "\\documentclass{article}\n"
                "\\begin{document}\n"
                "See Table~\\ref{tab:res}.\n"
                "\\input{sections/results}\n"
                "\\end{document}\n",
                encoding='utf-8',
            )
            included = "\\begin{table}\\caption{T}\\label{tab:res}\\begin{tabular}{l}A\\\\\\end{tabular}\\end{table}\n"
            target.write_text(included, encoding='utf-8')
            self.assertEqual(
                inspect('Cite tab:res with a live callout.', included, {}, project=root, target=target),
                [],
            )

    def test_texbuild_reports_all_overfull_boxes_and_resume_summary(self):
        import json
        import tempfile
        from demo import script
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            project = root / 'paper'
            project.mkdir()
            (project / 'main.tex').write_text(
                "\\documentclass[twocolumn]{article}\n"
                "\\begin{document}\n"
                "\\noindent\\rule{420pt}{2pt}\n\n"
                "\\noindent\\rule{460pt}{2pt}\n"
                "\\end{document}\n",
                encoding='utf-8',
            )
            out = root / 'build'
            tb_stdout = script('texbuild.py', '--project', project, '--out', out, expected=1)
            self.assertIn('overfull=2', tb_stdout)
            self.assertIn('passes=', tb_stdout)
            report = json.loads((out / 'build.json').read_text(encoding='utf-8'))
            self.assertEqual(report['status'], 'needs_review')
            self.assertEqual(len(report['overfull_boxes']), 2)
            self.assertGreater(report['overfull_boxes'][1]['pt'], report['overfull_boxes'][0]['pt'])
            self.assertIn('2 overfull box(es)', report['resume'])
            # Verify proof_contract CLI emits pdf_summary and handles missing target cleanly
            pc_out = json.loads(script(
                'proof_contract.py', '--project', project, '--target', 'main.tex',
                '--log', out / 'engine.log', '--pdf', out / 'manuscript.pdf',
            ))
            self.assertEqual(pc_out['pdf_summary']['pages'], 1)
            self.assertEqual(pc_out['pdf_summary']['overfull_boxes'], 2)
            script('proof_contract.py', '--target', root / 'does-not-exist.tex', expected=2)

    def test_control_char_findings_and_texbuild_hint(self):
        import json
        import tempfile
        from demo import script
        bad_tex = "\x08egin{longtable}{lr}\nA & 1\x0cootnote{note}\\\\\n\\end{longtable}\n"
        findings = inspect('', bad_tex, {})
        self.assertTrue(any('U+0008' in f and 'U+000C' in f for f in findings), findings)
        clean_tex = "\\begin{tabular}{lr}\n\tA & 1\\\\\n\\end{tabular}\n"
        self.assertEqual(inspect('', clean_tex, {}), [])
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            project = root / 'paper'
            project.mkdir()
            (project / 'main.tex').write_text(
                "\\documentclass{article}\n\\begin{document}\n\x08egin{tabular}{l}A\\\\\\end{tabular}\n\\end{document}\n",
                encoding='utf-8',
            )
            out = root / 'build'
            script('texbuild.py', '--project', project, '--out', out, expected=2)
            report = json.loads((out / 'build.json').read_text(encoding='utf-8'))
            self.assertEqual(report['status'], 'failed')
            self.assertTrue(any('U+0008' in h['message'] for h in report.get('repair_hints', [])), report)
            self.assertIn('U+0008', report.get('resume', ''))

    def test_noalign_hint_on_single_backslash_row(self):
        import json
        import tempfile
        from demo import script
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            project = root / 'paper'
            project.mkdir()
            (project / 'main.tex').write_text(
                "\\documentclass{article}\n\\begin{document}\n"
                "\\begin{tabular}{ll}\n"
                "A & B \\ \n"
                "\\hline\n"
                "1 & 2 \\\\\n"
                "\\end{tabular}\n\\end{document}\n",
                encoding='utf-8',
            )
            out = root / 'build'
            tb_out = script('texbuild.py', '--project', project, '--out', out, expected=2)
            report = json.loads((out / 'build.json').read_text(encoding='utf-8'))
            self.assertEqual(report['status'], 'failed')
            hints = report.get('repair_hints', [])
            self.assertTrue(any(h['line'] == 4 and r'\\' in h['message'] for h in hints), hints)
            self.assertIn('main.tex:4:', tb_out)

    def test_scaled_table_findings_blocks_table_masking_but_allows_figures(self):
        bad_resize = "\\resizebox{\\textwidth}{!}{%\n\\begin{tabular}{lllll}\nA & B & C & D & E \\\\\n\\end{tabular}}\n"
        bad_scale = "\\scalebox{0.72}{\\begin{tabularx}{\\linewidth}{lX}\nK & V \\\\\n\\end{tabularx}}\n"
        good_fig = "\\resizebox{0.8\\linewidth}{!}{\\includegraphics{fig_a.pdf}}\n"
        good_tab = "\\begin{tabular}{lp{6cm}}\nA & Wrapped text \\\\\n\\end{tabular}\n"
        self.assertTrue(any('resizebox' in f for f in inspect('', bad_resize, {})))
        self.assertTrue(any('scalebox' in f for f in inspect('', bad_scale, {})))
        self.assertEqual(inspect('', good_fig, {}), [])
        self.assertEqual(inspect('', good_tab, {}), [])

    def test_unprotected_footnotemark_in_caption_is_caught_by_lint_and_texbuild(self):
        import json
        import tempfile
        from demo import script
        bad_cap = "\\begin{longtable}{lr}\n\\caption{Batch masses\\footnotemark}\\label{tab:b}\\\\\n\\endfirsthead\nA & 1 \\\\\n\\end{longtable}\n"
        self.assertTrue(any('xfootnotemark' in f for f in inspect('', bad_cap, {})))
        ok_cap = "\\begin{longtable}{lr}\n\\caption[Batch masses]{Batch masses\\protect\\footnotemark}\\label{tab:b}\\\\\n\\endfirsthead\nA & 1 \\\\\n\\end{longtable}\n"
        self.assertEqual(inspect('', ok_cap, {}), [])
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            project = root / 'paper'
            project.mkdir()
            (project / 'main.tex').write_text(
                "\\documentclass{article}\n\\usepackage{longtable}\n\\begin{document}\n" + bad_cap + "\\end{document}\n",
                encoding='utf-8',
            )
            out = root / 'build'
            script('texbuild.py', '--project', project, '--out', out, expected=2)
            report = json.loads((out / 'build.json').read_text(encoding='utf-8'))
            self.assertEqual(report['status'], 'failed')
            self.assertTrue(any('footnotemark' in h['message'].lower() for h in report.get('repair_hints', [])), report)

    def test_font_hint_on_missing_fontspec_and_xdvipdfmx_driver_error(self):
        import tempfile
        from texbuild import font_hint
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'main.tex').write_text(
                "% !TeX program = xelatex\n\\documentclass{article}\n\\usepackage{xeCJK}\n"
                "\\setCJKmainfont{MissingCJKFont}\n\\begin{document}测试\\end{document}\n",
                encoding='utf-8',
            )
            h1 = font_hint(root, root, './main.tex:4: Package fontspec Error: The font "MissingCJKFont" cannot be found.', ['main.tex'])
            self.assertIsNotNone(h1)
            self.assertEqual((h1['file'], h1['line']), ('main.tex', 4))
            self.assertIn('kpsewhich', h1['message'])
            h2 = font_hint(root, root, 'Error 1 (driver return code) generating output;\nfile main.pdf may not be valid.', ['main.tex'])
            self.assertIsNotNone(h2)
            self.assertEqual((h2['file'], h2['line']), ('main.tex', 4))
            self.assertIn('xdvipdfmx', h2['message'])
            self.assertIsNone(font_hint(root, root, 'Output written on main.pdf (1 page).', ['main.tex']))

    def test_swallowed_footnotetext_inside_table_float(self):
        bad_float = (
            "\\begin{table}[t]\\centering\n"
            "\\begin{tabular}{ll}A & B\\footnotemark\\\\\\end{tabular}\n"
            "\\footnotetext{Swallowed by floating table.}\n"
            "\\end{table}\n"
        )
        good_linked = (
            "\\begin{table}[t]\\centering\n"
            "\\begin{tabular}{ll}A & B\\textsuperscript{a}\\\\\\end{tabular}\n"
            "\\par\\smallskip{\\raggedright\\footnotesize\\textsuperscript{a}\\,Linked note.\\par}\n"
            "\\end{table}\n"
        )
        self.assertTrue(any('swallows' in f for f in inspect('', bad_float, {})))
        self.assertEqual(inspect('', good_linked, {}), [])

    def test_hyperref_and_cleveref_publication_hygiene(self):
        bad_href = "\\documentclass{article}\n\\usepackage{hyperref}\n\\begin{document}Hi\\end{document}\n"
        good_href = "\\documentclass{article}\n\\usepackage[hidelinks]{hyperref}\n\\begin{document}Hi\\end{document}\n"
        good_setup = "\\documentclass{article}\n\\usepackage{hyperref}\n\\hypersetup{colorlinks=true}\n\\begin{document}Hi\\end{document}\n"
        self.assertTrue(any('hyperref' in f for f in inspect('', bad_href, {})))
        self.assertEqual(inspect('', good_href, {}), [])
        self.assertEqual(inspect('', good_setup, {}), [])
        bad_cref = "\\usepackage[hidelinks]{hyperref}\n\\usepackage{cleveref}\nSee \\cref{thm:main}.\n"
        good_cref1 = "\\usepackage[hidelinks]{hyperref}\n\\usepackage[capitalise]{cleveref}\nSee \\cref{thm:main}.\n"
        good_cref2 = "\\usepackage[hidelinks]{hyperref}\n\\usepackage{cleveref}\nSee \\Cref{thm:main}.\n"
        self.assertTrue(any('cleveref' in f for f in inspect('', bad_cref, {})))
        self.assertEqual(inspect('', good_cref1, {}), [])
        self.assertEqual(inspect('', good_cref2, {}), [])

    def test_redundant_approx_and_italic_math_units(self):
        self.assertTrue(any('approx' in f for f in inspect('', r'Runtime drops by $=\approx -71.9\%$.', {})))
        self.assertTrue(any('approx' in f for f in inspect('', r'Ratio $\approx = 3.56$.', {})))
        self.assertEqual(inspect('', r'Runtime drops by $\approx -71.9\%$.', {}), [])
        self.assertTrue(any('italic math mode' in f for f in inspect('', r'Mass is $12.50 mg$ and drift is $+4.35 K$.', {})))
        self.assertEqual(inspect('', r'Mass is $12.50\,\mathrm{mg}$ and drift is $+4.35\,\mathrm{K}$.', {}), [])
        self.assertEqual(inspect('', r'Algebraic $2g$ and $3K$ stay untouched.', {}), [])

    def test_underfull_10000_findings_and_pdf_summary(self):
        from proof_contract import underfull_10000_findings, pdf_summary, typeset_line_findings
        log = "Underfull \\hbox (badness 10000) in paragraph at lines 38--40\n[]\n"
        uf = underfull_10000_findings(log)
        self.assertEqual(len(uf), 1)
        self.assertIn('raggedright', uf[0])
        self.assertEqual(typeset_line_findings(log), [])
        self.assertEqual(pdf_summary(None, log).get('underfull_10000'), 1)

    def test_page_balance_orphan_and_trailing_pages(self):
        import json
        import tempfile
        from demo import script
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            proj1 = root / 'p1'
            proj1.mkdir()
            (proj1 / 'main.tex').write_text(
                "\\documentclass{article}\n\\usepackage{lscape}\n\\begin{document}\n"
                "Brief intro line.\n\\begin{landscape}\nWide content on page two.\n\\end{landscape}\n\\end{document}\n",
                encoding='utf-8',
            )
            out1 = root / 'b1'
            script('texbuild.py', '--project', proj1, '--out', out1, expected=0)
            pc1 = json.loads(script(
                'proof_contract.py', '--project', proj1, '--target', 'main.tex',
                '--log', out1 / 'engine.log', '--pdf', out1 / 'manuscript.pdf',
            ))
            self.assertTrue(any('nearly blank' in c for c in pc1['checks_to_resolve']), pc1)

            proj2 = root / 'p2'
            proj2.mkdir()
            (proj2 / 'main.tex').write_text(
                "\\documentclass{article}\n\\begin{document}\n" + ("Paragraph sentence. " * 220)
                + "\n\\clearpage\nShort trailing line.\n\\end{document}\n",
                encoding='utf-8',
            )
            out2 = root / 'b2'
            script('texbuild.py', '--project', proj2, '--out', out2, expected=0)
            pc2 = json.loads(script(
                'proof_contract.py', '--project', proj2, '--target', 'main.tex',
                '--log', out2 / 'engine.log', '--pdf', out2 / 'manuscript.pdf',
            ))
            self.assertTrue(any('sparse trailing spillover' in c for c in pc2['checks_to_resolve']), pc2)

    def test_texbuild_overfull_hint_on_twocolumn_table(self):
        import json
        import tempfile
        from demo import script
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            proj = root / 'p'
            proj.mkdir()
            (proj / 'main.tex').write_text(
                "\\documentclass[twocolumn]{article}\n\\begin{document}\n"
                "\\begin{table}[t]\n\\begin{tabular}{llll}\n"
                "VeryLongSolverIdentifierName & RuntimeValueMilliseconds & MemoryFootprintMB & ResidualNorm \\\\\n"
                "BlockSparseSolverVersionTwo & 41.600000 & 184.0000 & 1.5e-9 \\\\\n"
                "\\end{tabular}\n\\end{table}\n\\end{document}\n",
                encoding='utf-8',
            )
            out = root / 'b'
            tb_out = script('texbuild.py', '--project', proj, '--out', out, expected=1)
            report = json.loads((out / 'build.json').read_text(encoding='utf-8'))
            self.assertEqual(report['status'], 'needs_review')
            hints = report.get('repair_hints', [])
            self.assertTrue(any('tabularx' in h['message'] or 'table*' in h['message'] for h in hints), hints)
            self.assertIn('main.tex:', tb_out)

    def test_handoff_provenance_advisory_non_blocking(self):
        import json
        import tempfile
        from demo import script
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'case.json').write_text(
                json.dumps({'case_id': 'H99', 'output_contract': {'required': ['case_id', 'status', 'summary']}}),
                encoding='utf-8',
            )
            (root / 'shallow.json').write_text(
                json.dumps({'case_id': 'H99', 'status': 'completed', 'summary': 'We abstain on fatigue lifetime because data are not provided.', 'uncertainty': 'none', 'change_records': 'changes.diff'}),
                encoding='utf-8',
            )
            out1 = json.loads(script('handoff.py', '--case', root / 'case.json', '--result', root / 'shallow.json', expected=0))
            self.assertEqual(out1['status'], 'checked')
            self.assertEqual(len(out1.get('provenance_advisory', [])), 3)

            (root / 'good.json').write_text(
                json.dumps({
                    'case_id': 'H99', 'status': 'completed', 'summary': 'All verified.',
                    'sources': [{'claim': 'k_obs=0.04', 'source': 'kinetics.csv:3', 'target': 'main.tex:sec2'}],
                    'uncertainty': 'Fatigue lifetime omitted: absent from supplied files.',
                    'change_records': ['Updated kinetics table from kinetics.csv', 'changes.diff'],
                }),
                encoding='utf-8',
            )
            out2 = json.loads(script('handoff.py', '--case', root / 'case.json', '--result', root / 'good.json', expected=0))
            self.assertEqual(out2['status'], 'checked')
            self.assertNotIn('provenance_advisory', out2)

            (root / 'strict_case.json').write_text(
                json.dumps({'case_id': 'H99', 'output_contract': {'type': 'object', 'properties': {'case_id': {'type': 'string'}}, 'required': ['case_id'], 'additionalProperties': False}}),
                encoding='utf-8',
            )
            (root / 'strict_res.json').write_text(json.dumps({'case_id': 'H99'}), encoding='utf-8')
            out3 = json.loads(script('handoff.py', '--case', root / 'strict_case.json', '--result', root / 'strict_res.json', expected=0))
            self.assertNotIn('provenance_advisory', out3)

    def test_skill_md_line_budget_and_v4_rules(self):
        text = (SKILL / 'SKILL.md').read_text(encoding='utf-8')
        lines = text.splitlines()
        self.assertLessEqual(len(lines), 125, f'SKILL.md bloated to {len(lines)} lines')
        for marker in ('textsuperscript', 'hidelinks', 'Cref', 'quadrature', 'pdftoppm -png -r 250', 'provenance_advisory', 'HARD DELIVER-FIRST GATE'):
            self.assertIn(marker, text)

    def test_unescaped_texttt_underscore_and_tab_corrupted_command(self):
        import json
        import tempfile
        from demo import script
        self.assertTrue(any('underscore' in f for f in inspect('', r'See \texttt{sensor_cert.pdf}.', {})))
        self.assertEqual(inspect('', r'See \texttt{sensor\_cert.pdf}.', {}), [])
        self.assertTrue(any('tab-corrupted' in f for f in inspect('', "Header\textsuperscript{a}\n", {})))
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            proj = root / 'p'
            proj.mkdir()
            (proj / 'main.tex').write_text(
                "\\documentclass{article}\n\\begin{document}\nRead \\texttt{sensor_cert.pdf}.\n\\end{document}\n",
                encoding='utf-8',
            )
            out = root / 'b'
            script('texbuild.py', '--project', proj, '--out', out, expected=2)
            rep = json.loads((out / 'build.json').read_text(encoding='utf-8'))
            self.assertTrue(any('sensor\\_cert.pdf' in h['message'] for h in rep.get('repair_hints', [])), rep)

    def test_backmatter_index_page_not_flagged_as_sparse_spillover(self):
        import json
        import tempfile
        from demo import script
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            proj = root / 'p'
            proj.mkdir()
            (proj / 'main.tex').write_text(
                "\\documentclass{article}\n\\usepackage{makeidx}\n\\makeindex\n\\begin{document}\n"
                + ("Thermal conductivity\\index{thermal conductivity} is measured across steady-state layered films. " * 25)
                + "\n\\printindex\n\\end{document}\n",
                encoding='utf-8',
            )
            out = root / 'b'
            script('texbuild.py', '--project', proj, '--out', out, expected=0)
            pc = json.loads(script(
                'proof_contract.py', '--project', proj, '--target', 'main.tex',
                '--log', out / 'engine.log', '--pdf', out / 'manuscript.pdf',
            ))
            self.assertEqual(pc['pdf_summary']['pages'], 2)
            self.assertFalse(any('sparse trailing spillover' in c for c in pc['checks_to_resolve']), pc)
            self.assertIn('Proceed immediately to Step 4', pc.get('next_action', ''))

    def test_longtable_continuation_final_page_not_flagged_as_sparse_spillover(self):
        import json
        import tempfile
        from demo import script
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            proj = root / 'p'
            proj.mkdir()
            rows = "\n".join(f"Row-{i:02d} & {i * 1.5:.1f} \\\\" for i in range(1, 56))
            (proj / 'main.tex').write_text(
                "\\documentclass{article}\n\\usepackage{longtable}\n\\begin{document}\n"
                "\\begin{longtable}{lr}\n\\caption{Full rows.}\\label{tab:full}\\\\\n"
                "ID & Value \\\\\n\\endfirsthead\n\\caption[]{Full rows (continued).}\\\\\n"
                "ID & Value \\\\\n\\endhead\n" + rows + "\n\\end{longtable}\n\\end{document}\n",
                encoding='utf-8',
            )
            out = root / 'b'
            script('texbuild.py', '--project', proj, '--out', out, expected=0)
            pc = json.loads(script(
                'proof_contract.py', '--project', proj, '--target', 'main.tex',
                '--log', out / 'engine.log', '--pdf', out / 'manuscript.pdf',
            ))
            self.assertGreaterEqual(pc['pdf_summary']['pages'], 2)
            self.assertFalse(any('sparse trailing spillover' in c for c in pc['checks_to_resolve']), pc)
