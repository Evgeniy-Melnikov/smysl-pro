"""Select transcript excerpts, keeping the source line for each playable link."""
import re

HEADERS = {
    'decisions': r'принято решение|приняты (?:следующие )?решения|решения|решили|договорились|решено',
    'tasks': r'задачи|поручения|следующие задачи|план действий',
    'questions': r'открытые вопросы|остаются открытыми вопросы|нереш[её]нные вопросы',
}
HEADER = re.compile('^(?:' + '|'.join(f'(?P<{k}>{v})' for k,v in HEADERS.items())
                    + r')(?P<end>\s*[:.—-]\s*|$)', re.I)
NUMBER = re.compile(r'^(?:первое|второе|третье|четв[её]ртое|пятое|шестое|седьмое|восьмое|девятое|десятое|пункт \d+|\d{1,2})(?:\s*[.):,—-]\s*|$)', re.I)
NONCOMMIT = re.compile(r'\b(?:не (?:приняли решение|решено|планируем|решили|согласовали|утвердили|договорились|поручено|нужно|надо|требуется)|решени[ея] (?:ещ[её] |пока )?не принят[оы]|нет решений|не будем решать|может быть|возможно|предлагаю|пока (?:это )?только|необходимо ли|если|пока обсуждаем|обсуждали возможность|хотелось бы)\b')
DECISION = re.compile(r'\b(?:решили|согласовали|утвердили|договорились|принимаем решение|остановились на|постановили|решено|принято решение|приняли решение)\b')
TASK = re.compile(r'\b(?:подготовлю|подготовим|пришлю|отправлю|сделаю|проверим|сверим|откроем|надо|необходимо|поручено|нужно|должны|обязуюсь|доделаю|сделаем|посмотрим|запишу|исправлю|соберу|пришлите|подготовьте)\b')
ACTION = re.compile(r'\b(?!\w*дцать\b|пять\b|девять\b|десять\b|память\b|сеть\b|часть\b)[а-яё]{1,}(?:[аеиыоуяю]ть(?:ся)?|сти|зти|чь)\b')
DEADLINE = re.compile(r'\b(?:до|к|не позднее|в срок до)\s+(?:\d{1,2}\b|понедельник|вторник|сред[ые]|четверг|пятниц|суббот|воскресень|конц[ау])|\b(?:завтра|послезавтра)\b')
STOP = re.compile(r'^(?:итоги|итак|на этом|текущее состояние|(?:ну и )?в завершение|обсуждение|следующая тема|подвед[её]м итог|главный приоритет)\b')
QUESTION = re.compile(r'^(?:а )?(?:где|когда|каким образом|кто|стоит ли|как нам|как обеспечить|потребуется ли|какие)\b')

def segments(lines):
    """Keep punctuation boundaries and join soft ASR breaks once."""
    pending = ''
    first = 0
    for i, line in enumerate(lines, 1):
        for chunk in re.split(r'(?<=[.!?…;])\s+', line['text'].strip()):
            if not chunk:
                continue
            if pending and (HEADER.match(chunk) or NUMBER.match(chunk) or i-first >= 3):
                yield first, pending
                pending = ''
            if not pending:
                first = i
            pending = (pending+' '+chunk).strip()
            if pending[-1] in '.!?…;' or HEADER.fullmatch(pending) or NUMBER.fullmatch(pending):
                yield first, pending
                pending = ''
    if pending:
        yield first, pending

def evidence(lines, notes):
    out = {k: [] for k in HEADERS}
    seen = set()
    section = None
    last = 0
    numbered = False
    for n, text in segments(lines):
        if n-last > 2 or STOP.match(text.lower()):
            section, numbered = None, False
        header = HEADER.match(text)
        if header:
            section = next(k for k in HEADERS if header[k])
            last, numbered = n, False
            text = text[header.end():].strip()
            if not text:
                continue
        marker = NUMBER.match(text)
        if marker:
            numbered = True
            text = text[marker.end():].strip()
            if not text:
                continue
        text = text[0].upper() + text[1:]
        s = text.lower()
        key = re.sub(r'\W','',s)
        if not key:
            continue
        tag = None
        question = s.endswith('?') or QUESTION.match(s)
        action = ACTION.search(s)
        decision = DECISION.search(s)
        if re.search(r'^(?:остались |есть )?(?:ли )?(?:вопросы|вопросы есть|есть ли вопросы)\?$',s):
            section, numbered = None, False
            continue
        if question:
            if not re.search('как дела|меня слышно|слышно ли|есть ли вопросы',s):
                tag = 'questions'
            section = 'questions'
        elif NONCOMMIT.search(s):
            section = None
        elif decision and len(re.findall(r'\w+',s[decision.end():]))>=1:
            tag = 'decisions'
        elif section=='decisions' and action and (numbered or header or n in notes.get('decisions',[]) or n==last+1):
            tag = 'decisions'
        elif TASK.search(s) or (action and (section=='tasks' or s.startswith('задача ')
                or (DEADLINE.search(s) and (n in notes.get('tasks',[]) or re.match(r'^(?:[а-яё-]+(?:у|ю|е|ам|ям) |до |к |завтра )',s))))):
            tag = 'tasks'
        elif n in notes.get('tasks',[]) and re.search(r'\b(будем|на следующей неделе|планируем|передать|подготовить|проверить|исправить)\b',s):
            tag = 'tasks'
        elif n in notes.get('decisions',[]) and re.search(r'\b(выбрали|утверждено|приняли|одобрили|подтвердили)\b',s):
            tag = 'decisions'
        elif n in notes.get('questions',[]) and re.search(r'открытым остаётся|предстоит выяснить|ещё неясно',s):
            tag = 'questions'
        else:
            section = None
        numbered = False
        if tag:
            if tag != section:
                section = None
            last = n
            if key not in seen and len(s.split())>1:
                out[tag].append(dict(line=n,text=text))
                seen.add(key)
    return dict(summary=notes['summary'], **out)

