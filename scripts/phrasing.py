"""Mark an unarticulated single-line MusicXML score without changing note events."""
import xml.etree.ElementTree as ET
from pathlib import Path
import csv

def node(parent,tag):
    el=parent.find(tag)
    return ET.SubElement(parent,tag) if el is None else el

def notation(note):
    el=note.find('notations')
    if el is None:
        el=ET.Element('notations')
        note.insert(next((i for i,n in enumerate(note) if n.tag=='lyric'),len(note)),el)
    return el

def plan(xml,times,groups=None,breaths=None,marks=None):
    root=ET.parse(xml)
    if len(root.findall('part'))!=1 or root.findall('.//chord') or root.findall('.//slur'):
        raise ValueError('Use a fresh monophonic score without slurs')
    entries=[]
    rest=False
    for bar in root.findall('part/measure'):
        for n in bar.findall('note'):
            if n.find('rest') is not None:
                rest=True
                continue
            if n.find('grace') is not None: continue
            if n.find("tie[@type='stop']") is not None:
                entries[-1][2]=n
                continue
            pitch=n.find('pitch')
            midi=12*(int(pitch.findtext('octave'))+1)+'C D EF G A B'.index(pitch.findtext('step'))+int(float(pitch.findtext('alter','0')))
            entries.append([bar,n,n,midi,rest])
            rest=False
    N=len(entries)
    if N!=len(times) or not N: raise ValueError('Need one timing row per played note')
    gap=lambda i: times[i][0]-times[i-1][1]
    if breaths is None:
        breaths=[]
        start=times[0][0]
        for i in range(1,N):
            if gap(i)>=.42 and times[i][0]-start>=2.8:
                breaths.append(i)
                start=times[i][0]
    if groups is None:
        groups=[]
        first=0
        for i in range(1,N+1):
            if (i==N or i in breaths or entries[i][4] or gap(i)>.19
                or abs(entries[i][3]-entries[i-1][3]) not in range(1,6)
                or i-first>=4 or times[i][1]-times[first][0]>2.8):
                if i-first>=2: groups.append((first+1,i))
                first=i
    connected=set()
    used=set()
    for a,b in groups:
        if not 1<=a<b<=N or used.intersection(range(a,b+1)):
            raise ValueError('Invalid or overlapping slur')
        for j in range(a,b):
            if j in breaths or entries[j][4] or entries[j][3]==entries[j-1][3]:
                raise ValueError('Slur crosses rest, repeated attack or breath')
        used.update(range(a,b+1))
        connected.update(range(a+1,b+1))
        ET.SubElement(notation(entries[a-1][1]),'slur',type='start',number='1',placement='above')
        ET.SubElement(notation(entries[b-1][2]),'slur',type='stop',number='1')
    for j in breaths:
        if not 1<=j<N: raise ValueError('Invalid breath')
        ET.SubElement(node(notation(entries[j-1][2]),'articulations'),'breath-mark',placement='above').text='comma'
    for j,dyn in (marks or {1:'mp'}).items():
        bar,n=entries[j-1][:2]
        direction=ET.Element('direction',placement='below')
        ET.SubElement(ET.SubElement(ET.SubElement(direction,'direction-type'),'dynamics'),dyn)
        bar.insert(list(bar).index(n),direction)
    root.write(xml,encoding='utf-8',xml_declaration=True)
    with Path(xml).with_suffix('.phrasing.csv').open('w',newline='') as f:
        w=csv.writer(f)
        w.writerow(['index','start_s','end_s','midi','attack','breath_after'])
        for i,(a,b) in enumerate(times,1):
            w.writerow([i,a,b,entries[i-1][3],'slur' if i in connected else 'soft',int(i in breaths)])
