% !TeX program = xelatex
% 西安交通大学数据库实验报告（依用户提供的 Word 规范重新实现）
\NeedsTeXFormat{LaTeX2e}
\ProvidesClass{xjtudbreport}[2026/11/07 XJTU database lab report]
\LoadClass[UTF8,a4paper,zihao=-4,fontset=none]{ctexart}
\RequirePackage{geometry}
\RequirePackage{fontspec}
\RequirePackage{xeCJK}
\RequirePackage{graphicx}
\RequirePackage{xcolor}
\RequirePackage{tikz}
\RequirePackage{fancyhdr}
\RequirePackage{titlesec}
\RequirePackage{titletoc}
\RequirePackage{caption}
\RequirePackage{booktabs}
\RequirePackage{array}
\RequirePackage{longtable}
\RequirePackage{indentfirst}
\RequirePackage{setspace}
\RequirePackage{listings}
\RequirePackage{hyperref}
\RequirePackage{etoolbox}
\RequirePackage{chngcntr}
\setlength{\intextsep}{2pt}
\setlength{\textfloatsep}{2pt}
\RequirePackage{ifthen}

% 中文/西文字体集中配置：按 Word 模板要求，具体设定见 font-config.tex。
% 主体：宋体；一级/三级标题及图表标题：黑体；封面信息：楷体；
% 二级标题：Word 原文件样式为“华文仿宋”（规范统称“仿宋”）。
\InputIfFileExists{font-config.tex}{}{%
  \ClassError{xjtudbreport}{Missing font-config.tex}{Please keep font-config.tex next to xjtudbreport.cls.}%
}

% Word 规范文字：A4、四周2.5cm。实际文件左边距为2.8cm，
% 为了视觉尽可能一致，这里采用原 Word 文件的真实版心。
\geometry{a4paper,left=2.8cm,right=2.5cm,top=2.5cm,bottom=2.5cm,
          headheight=14pt,headsep=16pt,footskip=18pt}
\setlength{\parindent}{2em}
\setlength{\parskip}{0pt}
\setlength{\emergencystretch}{2em}
\linespread{1.1}
\AtBeginDocument{\fontsize{12pt}{20pt}\selectfont}
\setcounter{secnumdepth}{3}
\setcounter{tocdepth}{3}
\renewcommand{\thesection}{\arabic{section}}
\renewcommand{\thesubsection}{\thesection.\arabic{subsection}}
\renewcommand{\thesubsubsection}{\thesubsection.\arabic{subsubsection}}
\titleformat{\section}[hang]{\heiti\fontsize{16pt}{32pt}\selectfont}{\thesection.}{0.45em}{}
\titleformat{\subsection}[hang]{\fangsong\fontsize{14pt}{21pt}\selectfont}{\thesubsection}{0.45em}{}
\titleformat{\subsubsection}[hang]{\heiti\fontsize{14pt}{14pt}\selectfont}{\thesubsubsection}{0.45em}{}
\titlespacing*{\section}{0pt}{14pt}{25pt}
\titlespacing*{\subsection}{0pt}{9pt}{18pt}
\titlespacing*{\subsubsection}{0pt}{7pt}{12pt}

% 标题格式及页码自动联动
\titlecontents{section}[2em]{\songti\fontsize{10.5pt}{16pt}\selectfont}
  {\contentslabel[\thecontentslabel.]{2em}}{}{\titlerule*[0.4em]{.}\contentspage}
\titlecontents{subsection}[4em]{\songti\fontsize{10.5pt}{16pt}\selectfont}
  {\contentslabel[\thecontentslabel\enspace]{2.9em}}{}{\titlerule*[0.4em]{.}\contentspage}
\titlecontents{subsubsection}[6.9em]{\songti\fontsize{10.5pt}{16pt}\selectfont}
  {\contentslabel[\thecontentslabel\enspace]{3.5em}}{}{\titlerule*[0.4em]{.}\contentspage}

\renewcommand{\contentsname}{目\quad 录}
\newcommand{\dbtablefont}{\fontsize{10.5pt}{14pt}\selectfont\songti}
\counterwithin{figure}{section}
\counterwithin{table}{section}
\renewcommand{\thefigure}{\thesection-\arabic{figure}}
\renewcommand{\thetable}{\thesection-\arabic{table}}
\DeclareCaptionFont{dbcaption}{\heiti\fontsize{10.5pt}{14pt}\selectfont}
\captionsetup{font=dbcaption,justification=centering,singlelinecheck=true,labelsep=space}
\captionsetup[table]{position=top,skip=2pt}
\captionsetup[figure]{position=bottom,skip=18pt}
\renewcommand{\figurename}{图}
\renewcommand{\tablename}{表}
\graphicspath{{assets/}}

\definecolor{wordred}{RGB}{255,0,0}
\definecolor{wordyellow}{RGB}{255,255,0}
\hypersetup{hidelinks,pdfauthor={},pdftitle={数据库实验报告}}
\lstset{basicstyle=\ttfamily\footnotesize,frame=single,breaklines=true,columns=fullflexible,
        numbers=left,numberstyle=\scriptsize,showstringspaces=false}

% 基本信息：在 info.tex 中修改
\newcommand{\dbcollege}{软件学院}
\newcommand{\dbtitle}{***（根据所选需求起名字）}
\newcommand{\dbgrade}{**级}
\newcommand{\dbmajor}{**专业}
\newcommand{\dbclass}{**班}
\newcommand{\dbcourseid}{}
\newcommand{\dbgroup}{}
\newcommand{\dbstudent}{}
\newcommand{\dbstudentid}{}
\newcommand{\dbclassname}{}
\newcommand{\dbteacher}{}
\newcommand{\dbdate}{}
\newif\ifdbinstructions
\dbinstructionstrue
\newcommand{\dbnote}[1]{\ifdbinstructions\textcolor{wordred}{#1}\fi}

% 页眉只有正文才显示。Word 源文件页眉末尾有“**”占位，保持原文字样。
\fancypagestyle{dbbody}{%
  \fancyhf{}%
  \fancyhead[C]{\fontsize{9pt}{12pt}\selectfont\songti
    \dbgrade\dbmajor\dbclass 数据库前沿技术实验报告}%
  \fancyfoot[C]{\fontsize{10pt}{12pt}\selectfont\thepage}%
  \renewcommand{\headrulewidth}{0.4pt}%
  \renewcommand{\footrulewidth}{0pt}%
}
\fancypagestyle{dbtoc}{%
  \fancyhf{}%
  \fancyfoot[C]{\fontsize{9pt}{11pt}\selectfont\Roman{page}}%
  \renewcommand{\headrulewidth}{0pt}%
}

% 封面：绝对坐标沿用从原 Word 6 页 PDF 测得的位置（单位 pt）。
% 内容依然由 info.tex 中的命令控制，不是图片截屏。

\newcommand{\dbfield}[3]{%
  % 左侧标签：统一起始位置和宽度
  \node[anchor=north west, inner sep=0pt]
    at ([xshift=140pt,yshift=-#1pt]current page.north west)
    {{\fontsize{16pt}{32pt}\selectfont\heiti
      \makebox[64pt][s]{#2}：}};

  % 下划线
  \pgfmathsetmacro{\dbfieldy}{#1+20}
  \draw[line width=0.35pt]
    ([xshift=244pt,yshift=-\dbfieldy pt]current page.north west) --
    ([xshift=465pt,yshift=-\dbfieldy pt]current page.north west);

  % 填写内容：水平居中
  \node[anchor=north, inner sep=0pt]
    at ([xshift=354.5pt,yshift=-#1pt]current page.north west)
    {{\fontsize{16pt}{30pt}\selectfont\kaishu #3}};
}

\newcommand{\makedbcover}{%
 \clearpage
 \thispagestyle{empty}
 \begin{tikzpicture}[remember picture,overlay]
  \node[anchor=north west,inner sep=0pt] at ([xshift=161pt,yshift=-112pt]current page.north west)
    {\includegraphics[width=53pt,height=53pt]{xjtu-emblem.png}};
  \node[anchor=north west,inner sep=0pt] at ([xshift=214pt,yshift=-106pt]current page.north west)
    {\includegraphics[width=228pt,height=58pt]{xjtu-wordmark.png}};
  \node[anchor=north,inner sep=0pt] at ([xshift=297.5pt,yshift=-200pt]current page.north west)
    {{\fontsize{42pt}{52pt}\selectfont\heiti\dbcollege}};
  \node[anchor=north,inner sep=0pt] at ([xshift=297pt,yshift=-284pt]current page.north west)
    {{\fontsize{22pt}{30pt}\selectfont\heiti 数据库报告：\hspace{0.25em}\kaishu\underline{\dbtitle}}};
  \ifdbinstructions
   % 以下每行采用原 Word 源件的精确基线位置（17.5pt）。
   \node[anchor=north west,inner sep=0pt] at ([xshift=80pt,yshift=-318.5pt]current page.north west)
     {{\color{wordred}\songti\fontsize{10.5pt}{13pt}\selectfont 以上三行均居中，其中：}};
   \node[anchor=north west,inner sep=0pt] at ([xshift=102pt,yshift=-336pt]current page.north west)
     {{\color{wordred}\songti\fontsize{10.5pt}{13pt}\selectfont 第一行为黑体小初号}};
   \node[anchor=north west,inner sep=0pt] at ([xshift=102pt,yshift=-353.5pt]current page.north west)
     {{\color{wordred}\songti\fontsize{10.5pt}{13pt}\selectfont 第二行为黑体二号}};
   \node[anchor=north west,inner sep=0pt] at ([xshift=102pt,yshift=-371pt]current page.north west)
     {{\color{wordred}\songti\fontsize{10.5pt}{13pt}\selectfont 第二行“题目：”为黑体二号，自己题目为楷体二号下划线}};
   \node[anchor=north west,inner sep=0pt] at ([xshift=102pt,yshift=-388.5pt]current page.north west)
     {{\color{wordred}\songti\fontsize{10.5pt}{13pt}\selectfont 页面为A4纸，四周边距均为2.5cm，正文小四号宋体，行间距固定值20磅，文档网格}};
   \node[anchor=north west,inner sep=0pt] at ([xshift=80pt,yshift=-406pt]current page.north west)
     {{\color{wordred}\songti\fontsize{10.5pt}{13pt}\selectfont 为40*40，文中表格标题为黑体5号居中，表格内容为5号宋体，图说为5号黑体居中。页}};
   \node[anchor=north west,inner sep=0pt] at ([xshift=80pt,yshift=-423.5pt]current page.north west)
     {{\color{wordred}\songti\fontsize{10.5pt}{13pt}\selectfont 码居中、页眉为“**级**专业**班数据库实验报告”，页眉从正文开始才有。}};
   \node[anchor=north west,inner sep=0pt] at ([xshift=80pt,yshift=-441pt]current page.north west)
     {{\color{wordred}\songti\fontsize{10.5pt}{13pt}\selectfont 以下冒号前为黑体三号，冒号后为楷体三号}};
   \node[anchor=north,inner sep=1.5pt,fill=wordyellow] at ([xshift=297pt,yshift=-456pt]current page.north west)
    {{\songti\color{wordred}\fontsize{10pt}{12pt}\selectfont （提交电子、纸质版本时候，这些红色的说明文字删除掉）}};
  \fi

  \dbfield{487}{选课编号}{\dbcourseid}
  \dbfield{522}{分组编号}{\dbgroup}
  \dbfield{557}{姓\hfill 名}{\dbstudent}
  \dbfield{592}{学\hfill 号}{\dbstudentid}
  \dbfield{627}{班\hfill 级}{\dbclassname}
  \dbfield{662}{指导老师}{\dbteacher}
  \dbfield{697}{完成日期}{\dbdate}

  \ifdbinstructions
   \node[anchor=north west,inner sep=0pt] at ([xshift=80pt,yshift=-725pt]current page.north west)
     {{\color{wordred}\songti\fontsize{10.5pt}{15pt}\selectfont 此处为分节符不是分页符，本页无页码}};
  \fi
 \end{tikzpicture}
 \null\clearpage
}

\newcommand{\makedbtoc}{%
 \pagenumbering{Roman}\setcounter{page}{1}%
 \pagestyle{dbtoc}%
 \begingroup
  \setlength{\parindent}{0pt}%
  \vspace*{-31pt}%
  \begin{center}{\heiti\fontsize{12pt}{17pt}\selectfont 目\quad 录}\end{center}%
  \vspace{-11pt}%
  \@starttoc{toc}%
 \endgroup
 \ifdbinstructions\par\vspace{15pt}\noindent\dbnote{此处插入分节符}\fi
 \clearpage
 \pagenumbering{arabic}\setcounter{page}{1}%
 \pagestyle{dbbody}%
}

\endinput
