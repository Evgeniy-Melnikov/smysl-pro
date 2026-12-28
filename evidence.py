"""Conservative source checks for a small local language model."""
import re

def evidence(lines, notes):
    # Keep only direct quotes. Rules compensate for mislabelled or omitted ASR turns.
    seen=set()
    out={k:[] for k in ('decisions','tasks','questions')}
    for n,line in enumerate(lines,1):
        for sentence in re.split(r'(?<=[.!?])\s+',line['text']):
            if not sentence.endswith(('.', '!', '?', '…')) and n<len(lines) and sentence and line['text'].endswith(sentence):
                sentence+=' '+re.split(r'(?<=[.!?])\s+',lines[n]['text'])[0]
            s=sentence.strip().lower()
            key=re.sub(r'\W','',s)
            if not key or key in seen:continue
            seen.add(key)
            if re.search(r'\b(не решили|не договорились|решение не принято|нет решений|пока не решили|не будем решать)\b',s):
                continue
            question=s.endswith('?') or re.match(r'^(а )?(где|когда|каким образом|кто|стоит ли|как нам)\b',s)
            decision=re.search(r'\b(решили|согласовали|утвердили|договорились|принимаем решение|остановились на|постановили|решено|принято решение)\b',s)
            task=re.search(r'\b(подготовлю|подготовим|пришлю|отправлю|сделаю|проверим|сверим|откроем|надо|необходимо|поручено|нужно|должны|обязуюсь|доделаю|сделаем|посмотрим|запишу|задача|исправлю|соберу|пришлите|подготовьте)\b',s)
            tag=None
            if question and not re.search(r'как дела|меня слышно|слышно ли|есть ли вопросы',s):tag='questions'
            elif decision and not question:tag='decisions'
            elif not question and not re.search(r'не нужно|не надо|не требуется|может быть|пока только|пока это только',s):
                if task or (n in notes['tasks'] and re.search(r'\b(будем|завтра|до пятницы|к понедельнику|на следующей неделе|планируем|передать|подготовить|проверить|исправить)\b',s)):
                    tag='tasks'
                elif n in notes['decisions'] and re.search(r'\b(выбрали|утверждено|приняли|одобрили|подтвердили)\b',s):
                    tag='decisions'
                elif n in notes['questions'] and re.search(r'открытым остаётся|предстоит выяснить|остаётся уточнить|ещё неясно',s):
                    tag='questions'
            if tag:out[tag].append(dict(line=n,text=sentence.strip()))
    return dict(summary=notes['summary'],**out)
