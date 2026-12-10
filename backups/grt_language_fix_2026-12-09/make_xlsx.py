import json
from openpyxl import Workbook
from openpyxl.styles import Font,PatternFill,Alignment,Border,Side
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE as BAD
from datetime import date
D=json.load(open('verification_sheet.json'));H=D['H'];wb=Workbook();S=wb.active;S.title='Summary'
red=PatternFill('solid',fgColor='C00A1E');gold=PatternFill('solid',fgColor='F3E3B3');W=Font(bold=True,color='FFFFFF');line=Border(bottom=Side(style='thin',color='DDDDDD'))
K=['Meta ad','Own Instagram','Influencer post']
def head(ws,r,vals):
  for i,v in enumerate(vals,1):
    c=ws.cell(r,i,v);c.fill=red;c.font=W;c.alignment=Alignment(wrap_text=True,vertical='center')
S['A1']='AP & Telangana: the numbers behind the Competition slide';S['A1'].font=Font(bold=True,size=14)
S['A2']='Meta ads: started since 1 Apr 2026 or still live. Instagram: posted since 1 Apr 2026. Counts come from the rows in each brand tab.'
head(S,4,['Brand','Meta ads','Own Instagram','Influencer posts'])
n=len(D['tabs'])
for j,(t,l) in enumerate(D['tabs']):
  r=5+j;c=S.cell(r,1,t);c.hyperlink=f"#'{t}'!A1";c.font=Font(bold=t=='GRT',color='0B57D0',underline='single')
  for i,k in enumerate(K):S.cell(r,2+i,f"=COUNTIF('{t}'!$B$6:$B,\"{k}\")" if 0 else f"=COUNTIF('{t}'!$B$6:$B${5+len(l)},\"{k}\")")
  for i in range(1,5):
    S.cell(r,i).border=line
    if t=='GRT':S.cell(r,i).fill=gold
r=5+n;S.cell(r,1,'All rivals (without GRT)')
for i in 'BCD':S[f'{i}{r}']=f'=SUM({i}6:{i}{r-1})'
for i in range(1,5):S.cell(r,i).font=Font(bold=True)
notes=['How to read this','A row counts when it is in Telugu, or names a place in Andhra Pradesh or Telangana. Column F of each tab says which.',
'The slide chart shows the 9 rivals with the most Meta ads (282). Joy Alukkas, GIVA, Goyaz and Kalyan have 1 or 2 each and make up the rest of the total here.',
'Own Instagram on the deck totals 125 for 8 rivals. GIVA, Jos Alukkas and Thangamayil have 1 post each and are included in the total here.',
'An influencer post made with several creators counts once. All of its creators are listed in the row.',
'Two Amethyst Store posts are on its own page and are also creator collabs, so they appear under both headings.',
'Views, likes and comments are as of the last saved scan. Spoken words come from machine transcription and contain spelling errors.',
'Counts are ads and posts. They are not spend. Do not add Meta and Instagram together.']
for i,x in enumerate(notes):
  S.cell(r+2+i,1,x).font=Font(bold=i==0)
S.column_dimensions['A'].width=26
for x in 'BCD':S.column_dimensions[x].width=18
S.freeze_panes='A5'
wid=[6,17,12,12,11,28,28,42,55,45,45,13,16,18,20,11,10,11]
for t,l in D['tabs']:
  ws=wb.create_sheet(t);ws['A1']=f'{t}: AP & Telangana';ws['A1'].font=Font(bold=True,size=14)
  for i,k in enumerate(['Meta ads','Own Instagram','Influencer posts']):
    ws.cell(2+0,2+i*2,k).font=Font(bold=True);ws.cell(2,3+i*2,f'=COUNTIF($B$6:$B${5+len(l)},"{K[i]}")').font=Font(bold=True)
  ws['A3']='Every row below is one ad or post that was counted.';head(ws,5,H)
  for y,row in enumerate(l,6):
    for x,v in enumerate(row,1):
      if isinstance(v,str):v=BAD.sub('',v)
      if x==3:v=date.fromisoformat(v)
      if v=='':v=None
      c=ws.cell(y,x,v);c.border=line;c.alignment=Alignment(vertical='top')
      if isinstance(v,str):c.data_type='s'
      if x==3:c.number_format='dd mmm yyyy'
      if x>=16:c.number_format='#,##0'
      if x==8:c.hyperlink=v;c.font=Font(color='0B57D0',underline='single')
    ws.row_dimensions[y].height=18
  for i,w in enumerate(wid):ws.column_dimensions[chr(65+i)].width=w
  ws.freeze_panes='D6';ws.auto_filter.ref=f'A5:R{5+len(l)}'
wb.save('GRT_AP_Telangana_verification.xlsx')
