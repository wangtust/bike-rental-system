"""Render the evidence Markdown into a copy of the user's XJTU LaTeX template."""
import json
import re
import shutil
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'report'/'latex'

def escape(s):
    mapping={'\\':r'\textbackslash{}','&':r'\&','%':r'\%','$':r'\$','#':r'\#','_':r'\_','{':r'\{','}':r'\}','~':r'\textasciitilde{}','^':r'\textasciicircum{}'}
    return ''.join(mapping.get(c,c) for c in s)

def inline(s):
    # Inline code uses a smaller normal font, with explicit breaks at path separators.
    parts=re.split(r'(`[^`]*`)',s)
    out=[]
    for part in parts:
        if part.startswith('`'):
            value=escape(part[1:-1]).replace('/',r'/\allowbreak{}').replace(r'\_',r'\_\allowbreak{}')
            out.append(r'{\small '+value+'}')
        else:
            fragments=re.split(r'(https?://[^\s]+)',part)
            out.append(''.join((r'\url{'+x+'}') if re.match(r'https?://',x) else escape(x).replace('**','') for x in fragments))
    return ''.join(out)

def main():
    text=(ROOT/'report'/'COURSE_REPORT.md').read_text()
    text=text.replace('数据库使用第1—10项对应第1—8章，核心技术实现对应第9—11章，测试截图及输出对应第12章。','数据库使用第1—10项对应本报告第1—5章，核心技术实现、测试与总结对应第6章。')
    text=text.replace('第4章的补充业务集成测试和第7章并发实验','第5章的业务集成测试和并发实验')
    lines=text.splitlines();out=[];i=0;started=False;logical=False;chapter=0;last_heading='实验结果'
    def emit(s):out.append(s)
    while i<len(lines):
        line=lines[i]
        if line.startswith('## '):
            started=True
            title=re.sub(r'^\d+\s+','',line[3:]);last_heading=title;num=int(re.match(r'## (\d+)',line).group(1))
            if num==1:emit(r'\section{需求分析}')
            elif num==2:emit(r'\clearpage\section{概念结构设计}')
            elif num==3:emit(r'\section{物理结构设计}')
            elif num==4:emit(r'\section{数据库功能实现与实验}'+'\n'+r'\subsection{'+inline(title)+'}')
            elif num==9:emit(r'\section{数据库核心技术实现与测试}'+'\n'+r'\subsection{'+inline(title)+'}')
            else:emit(r'\subsection{'+inline(title)+'}')
            chapter=num
        elif not started:i+=1;continue
        elif line.startswith('### '):
            cmd='subsection' if chapter in [2,3] else 'subsubsection'
            emit('\\'+cmd+'{'+inline(line[4:])+'}')
        elif chapter==2 and re.match(r'1\. `users',line) and not logical:
            emit(r'\section{逻辑结构设计}'+'\n'+r'\subsection{关系模式、候选键与外键}')
            emit(inline(line)+r'\par');logical=True
        elif line.startswith('```'):
            language=line[3:];buf=[];i+=1
            while i<len(lines) and not lines[i].startswith('```'):buf.append(lines[i]);i+=1
            lang={'sql':'SQL','python':'Python'}.get(language,'')
            opt=('language='+lang+',') if lang else ''
            emit('\\begin{lstlisting}['+opt+'breaklines=true,basicstyle=\\ttfamily\\scriptsize,breakatwhitespace=false]\n'+'\n'.join(buf)+'\n\\end{lstlisting}')
        elif line.startswith('|') and i+1<len(lines) and re.match(r'^\|[\s:|\-]+$',lines[i+1]):
            rows=[]
            while i<len(lines) and lines[i].startswith('|'):
                if not re.match(r'^\|[\s:|\-]+$',lines[i]):rows.append([x.strip() for x in lines[i].strip('|').split('|')])
                i+=1
            # Long hashes remain in raw JSON; report indicates equality instead of breaking a 64-char cell.
            for row in rows:
                for j,v in enumerate(row):
                    if re.fullmatch('[0-9a-f]{64}',v):row[j]=v[:12]+'…（完整值见JSON）'
            cols=len(rows[0]);width=(15.2-(cols-1)*.18)/cols
            if cols>=8:
                # Per-run performance table becomes two tables to keep values readable.
                indices=[list(range(0,7)),[0,1,2]+list(range(7,cols))]
            else:indices=[list(range(cols))]
            for idx in indices:
                n=len(idx);w=(15.2-(n-1)*.18)/n
                spec='@{}'+''.join('>{\\raggedright\\arraybackslash}p{'+f'{w:.2f}'+'cm}' for _ in idx)+'@{}'
                emit('\\begingroup\\fontsize{8.5}{12}\\selectfont\n\\setlength{\\tabcolsep}{2.5pt}\n\\begin{longtable}{'+spec+'}\n\\caption{'+inline(last_heading)+'记录}\\\\\n\\toprule')
                emit(' & '.join(inline(rows[0][j]) for j in idx)+r' \\ \midrule\endhead')
                for row in rows[1:]:emit(' & '.join(inline(row[j]) for j in idx)+r' \\')
                emit(r'\bottomrule\end{longtable}\endgroup')
            continue
        elif line.startswith('!['):
            m=re.match(r'!\[(.*?)\]\((.*?)\)',line)
            if m:
                file=Path(m[2]).name
                if file=='er_diagram.png':file='er_diagram.pdf'
                if file=='er_diagram.pdf':
                    emit(r'\begin{center}\begin{minipage}{\linewidth}\centering'+'\n'+r'\includegraphics[width=.96\linewidth,height=.49\textheight,keepaspectratio]{../figures/'+file+'}\n'+r'\captionof{figure}{'+inline(m[1])+'}\n'+r'\end{minipage}\end{center}')
                    i+=1
                    continue
                emit(r'\begin{figure}[htbp]\centering'+'\n'+r'\includegraphics[width=\linewidth,height=.70\textheight,keepaspectratio]{../figures/'+file+'}\n'+r'\caption{'+inline(m[1])+'}\n'+r'\end{figure}')
        elif line.strip():emit(inline(line)+r'\par')
        else:emit('')
        i+=1
    (BASE/'sections'/'database-content.tex').write_text('\n'.join(out)+'\n')
    (BASE/'main.tex').write_text(r'''% !TeX program = xelatex
\documentclass{xjtudbreport}
\input{info.tex}
\dbinstructionsfalse
\usepackage{upquote}
\usepackage{xurl}
\setmonofont{DejaVu Sans Mono}[Scale=0.78]
\hypersetup{hypertexnames=false,pdftitle={城市公共自行车租赁管理系统设计与实现},pdfauthor={王帅}}
\begin{document}
\makedbcover
\makedbtoc
\input{sections/database-content.tex}
\end{document}
''')
    (BASE/'Makefile').write_text('all:\n\tMKTEXTFM=0 latexmk -xelatex -interaction=nonstopmode -halt-on-error -outdir=build main.tex\n\nclean:\n\tlatexmk -c -outdir=build main.tex\n')
    print('LaTeX source:',BASE)
if __name__=='__main__':main()
