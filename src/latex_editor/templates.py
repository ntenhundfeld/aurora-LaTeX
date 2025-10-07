from __future__ import annotations

from dataclasses import dataclass
from typing import Dict


def _strip_leading_newline(text: str) -> str:
    return text.lstrip("\n")


@dataclass
class Template:
    name: str
    description: str
    content: str


TEMPLATES: Dict[str, Template] = {
    "article": Template(
        name="Academic Article",
        description="A minimal article template with abstract and sections.",
        content=_strip_leading_newline(
            r"""
\documentclass[11pt]{article}
\usepackage[a4paper, margin=1in]{geometry}
\usepackage{amsmath, amssymb}
\usepackage{graphicx}
\usepackage{hyperref}

\title{An Elegant Article}
\author{Your Name}
\date{\today}

\begin{document}
\maketitle

\begin{abstract}
A succinct abstract introducing the main points of your work.
\end{abstract}

\section{Introduction}
Your engaging introduction goes here.

\section{Main Results}
Present beautiful mathematics, compelling arguments, or insightful data.

\section{Conclusion}
Summarise key takeaways and future work.

\bibliographystyle{plain}
\bibliography{references}
\end{document}
"""
        ),
    ),
    "report": Template(
        name="Technical Report",
        description="Includes front matter and chapter structure.",
        content=_strip_leading_newline(
            r"""
\documentclass[12pt]{report}
\usepackage[margin=1in]{geometry}
\usepackage{setspace}
\usepackage{graphicx}
\usepackage{booktabs}
\usepackage{hyperref}

\onehalfspacing

\begin{document}
\begin{titlepage}
    \centering
    {\Large\bfseries Project Title \par}
    \vspace{2cm}
    {\large Author Name \par}
    \vspace{1cm}
    {\large \today \par}
\end{titlepage}

\chapter{Overview}
Set the scene for your report.

\chapter{Design}
Document decisions and rationale.

\chapter{Implementation}
Describe the build and highlight results.

\appendix
\chapter{Appendix}
Supplementary material.
\end{document}
"""
        ),
    ),
    "beamer": Template(
        name="Presentation Slides",
        description="A Beamer template with title and content slides.",
        content=_strip_leading_newline(
            r"""
\documentclass{beamer}
\usetheme{metropolis}
\usecolortheme{spruce}

\title{Captivating Presentation}
\subtitle{A subtitle for context}
\author{Speaker Name}
\date{\today}

\begin{document}
\begin{frame}
    \titlepage
\end{frame}

\begin{frame}{Agenda}
    \tableofcontents
\end{frame}

\section{Introduction}
\begin{frame}{Welcome}
    Key message here.
\end{frame}

\section{Main Topic}
\begin{frame}{Insight}
    \begin{itemize}
        \item Highlight a point
        \item Back it with evidence
    \end{itemize}
\end{frame}

\section{Conclusion}
\begin{frame}{Wrap-Up}
    Summarise and invite questions.
\end{frame}
\end{document}
"""
        ),
    ),
}


def default_template_key() -> str:
    return "article"
