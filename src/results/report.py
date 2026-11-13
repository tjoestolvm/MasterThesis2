"""A PDF of LaTeX tables and figures for reading without a LaTeX editor (needs pdflatex on PATH).

The tables are the same .tex files the thesis uses; each gets its caption (the comment on its first
line) as a heading. Nothing is written if pdflatex is missing.
"""
from pathlib import Path
import shutil
import subprocess
import tempfile

PREAMBLE = r"""\documentclass[10pt]{article}
\usepackage[a4paper,landscape,margin=1.5cm]{geometry}
\usepackage[T1]{fontenc}
\usepackage{booktabs,graphicx,array}
\setlength{\parindent}{0pt}
\begin{document}
"""


def build(title, tables, figures, out_pdf):
    """Compile `tables` (.tex files) and `figures` (.png files) into one PDF; returns False without pdflatex."""
    if shutil.which("pdflatex") is None:
        print(f"pdflatex not found: {Path(out_pdf).name} not written")
        return False
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        parts = [PREAMBLE, rf"{{\Large {title}}}\par\bigskip" + "\n"]
        for i, path in enumerate(tables):
            path = Path(path)
            lines = path.read_text(encoding="utf-8").splitlines()
            caption = lines[0].lstrip("% ") if lines and lines[0].startswith("%") else ""
            name = f"t{i}.tex"
            (tmp / name).write_text("\n".join(lines[1:] if caption else lines) + "\n", encoding="utf-8")
            parts.append(rf"\section*{{\texttt{{{path.name.replace('_', chr(92) + '_')}}}}}" + "\n"
                         + caption.replace("%", r"\%") + r"\par\medskip" + "\n"
                         + r"{\footnotesize\input{" + name + "}}" + "\n" + r"\clearpage" + "\n")
        for i, path in enumerate(figures):
            path = Path(path)
            name = f"f{i}.png"
            shutil.copy(path, tmp / name)
            parts.append(rf"\section*{{\texttt{{{path.name.replace('_', chr(92) + '_')}}}}}" + "\n"
                         + r"\begin{center}\includegraphics[height=0.82\textheight,width=\linewidth,keepaspectratio]{"
                         + name + r"}\end{center}" + "\n" + r"\clearpage" + "\n")
        parts.append(r"\end{document}")
        (tmp / "report.tex").write_text("".join(parts), encoding="utf-8")
        run = subprocess.run(["pdflatex", "-interaction=nonstopmode", "-halt-on-error", "report.tex"],
                             cwd=tmp, capture_output=True, text=True, encoding="utf-8", errors="replace")
        if run.returncode != 0:
            raise RuntimeError(f"pdflatex failed for {Path(out_pdf).name}:\n" + run.stdout[-3000:])
        shutil.copy(tmp / "report.pdf", out_pdf)
    return True
