import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from evidence import evidence

def extract(*texts):
    indices=list(range(1,len(texts)+1))
    return evidence([{'text':s} for s in texts],
        dict(summary='Тест', decisions=indices, tasks=indices, questions=indices))

class Protocol(unittest.TestCase):
    def test_list_and_handoff(self):
        r=extract('Принято решение. Первое: открыть магазин.', 'Второе. Сохранить план. Третье.',
            'Поменять вывеску. Задачи.', 'Марии до 12 апреля провести осмотр.',
            'Совместно проверить договор.', 'Открытые вопросы: какой бюджет? Кто ответит?')
        self.assertEqual([x['line'] for x in r['decisions']],[1,2,3])
        self.assertEqual(r['decisions'][2]['text'],'Поменять вывеску.')
        self.assertEqual(r['tasks'][0],dict(line=4,text='Марии до 12 апреля провести осмотр.'))
        self.assertEqual(len(r['tasks']),2)
        self.assertEqual(len(r['questions']),2)

    def test_negative(self):
        for phrase in ['Решение не принято.', 'Мы не договорились открыть офис.',
                       'Не нужно проверять договор.', 'Предлагаю проверить договор.',
                       'Пока не решили, как поступить.', 'Сегодня 27 марта двадцать шестого года.',
                       'Принято решение.', 'Задачи.', 'Поручения.', 'Есть ли вопросы?',
                       'Возможно, завтра подготовить отчёт.', 'Пока только идея.']:
            with self.subTest(phrase=phrase):
                self.assertFalse(any(extract(phrase)[k] for k in ('decisions','tasks','questions')))

    def test_dedup_and_split(self):
        r=extract('Договорились отправить смету.', 'Договорились отправить смету.',
                  'Задачи. Директору до 14 мая', 'проверить документы.', 'Итоги. Это важно.')
        self.assertEqual(len(r['decisions']),1)
        self.assertEqual(r['tasks'],[dict(line=3,text='Директору до 14 мая проверить документы.')])

    def test_empty_model(self):
        r=evidence([{'text':t} for t in ['Решения:', 'Первое.', 'Сохранить расписание.',
            'Задачи:', 'Ивану подготовить договор.', 'Где встретимся?']],dict(summary=''))
        self.assertEqual([len(r[k]) for k in ('decisions','tasks','questions')],[1,1,1])

    def test_direct_and_question(self):
        r=extract('Проверим расчёты. Решили открыть филиал. Нужно ли закрыть старый офис?')
        self.assertEqual([len(r[k]) for k in ('decisions','tasks','questions')],[1,1,1])

if __name__=='__main__':unittest.main()
