# -*- coding: utf-8 -*-
"""情感分析引擎单元测试（标准库 unittest，无需 pytest）

运行：..\py38env\python.exe tests\test_analyzer.py
"""
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import analyzer  # noqa: E402


class TestSentiment(unittest.TestCase):

    def test_positive(self):
        cases = [
            '这家店的服务态度真的很好，菜品也很新鲜，下次还会再来！',
            '质量超出预期，物流也快，物美价廉，强烈推荐给大家',
            '用了一周感觉非常流畅，界面清晰易懂，性价比高，值得回购',
        ]
        for t in cases:
            r = analyzer.analyze(t)
            self.assertEqual(r['sentiment'], '正面', '%s -> %s (score=%s)' % (t, r['sentiment'], r['score']))

    def test_negative(self):
        cases = [
            '太差了，等了一个小时才上菜，服务员态度恶劣，再也不来了',
            '收到就是破损的，客服还一直敷衍，申请退款拖了三天，非常失望',
            '质量很差，用两天就闪退卡顿，纯粹浪费钱，差评',
        ]
        for t in cases:
            r = analyzer.analyze(t)
            self.assertEqual(r['sentiment'], '负面', '%s -> %s (score=%s)' % (t, r['sentiment'], r['score']))

    def test_neutral(self):
        cases = [
            '今天下午三点下单，四点到货，包装是纸盒',
            '商品规格为 500ml，生产日期见瓶身，说明书共 12 页',
            '门店位于二楼，营业时间上午九点到晚上九点',
        ]
        for t in cases:
            r = analyzer.analyze(t)
            self.assertEqual(r['sentiment'], '中性', '%s -> %s (score=%s)' % (t, r['sentiment'], r['score']))

    def test_negation(self):
        """否定词必须翻转情感词极性。"""
        r = analyzer.analyze('不是很满意，和预期有差距')
        self.assertNotEqual(r['sentiment'], '正面', '否定句不应判为正面，实际 %s / %s' % (r['sentiment'], r['score']))

    def test_emoji(self):
        pos = analyzer.analyze('服务很好 👍')
        neg = analyzer.analyze('太让人失望了 😡')
        self.assertEqual(pos['sentiment'], '正面')
        self.assertEqual(neg['sentiment'], '负面')

    def test_empty(self):
        for t in ('', '   ', '\n\t '):
            with self.assertRaises(ValueError):
                analyzer.analyze(t)

    def test_long_text(self):
        r = analyzer.analyze('服务态度很好，' * 500)
        self.assertLessEqual(len(r['text']), 2000)
        self.assertIn(r['sentiment'], ('正面', '中性', '负面'))

    def test_keywords(self):
        r = analyzer.analyze('这家餐厅环境干净整洁，服务员热情周到，菜品新鲜美味，价格也实惠')
        self.assertGreater(len(r['keywords']), 0)
        self.assertLessEqual(len(r['keywords']), 10)
        for pair in r['keywords']:
            self.assertEqual(len(pair), 2)
            self.assertIsInstance(pair[1], float)

    def test_probabilities(self):
        r = analyzer.analyze('体验还不错')
        total = r['prob_positive'] + r['prob_neutral'] + r['prob_negative']
        self.assertAlmostEqual(total, 1.0, delta=0.01)
        self.assertGreaterEqual(r['confidence'], 0.5)
        self.assertLessEqual(r['confidence'], 1.0)

    def test_offline_fallback(self):
        """模拟 jieba / SnowNLP 都缺失，系统必须仍能判定。"""
        old_j, old_s = analyzer.HAS_JIEBA, analyzer.HAS_SNOWNLP
        try:
            analyzer.HAS_JIEBA = False
            analyzer.HAS_SNOWNLP = False
            good = analyzer.analyze('服务态度真的很好，非常满意，强烈推荐')
            bad = analyzer.analyze('质量很差，客服态度恶劣，非常失望，差评')
            self.assertEqual(good['sentiment'], '正面')
            self.assertEqual(bad['sentiment'], '负面')
            self.assertEqual(good['model_version'], 'LexiconOnly-v1.0')
        finally:
            analyzer.HAS_JIEBA, analyzer.HAS_SNOWNLP = old_j, old_s

    def test_engine_status(self):
        s = analyzer.engine_status()
        self.assertIn('version', s)
        self.assertIn('thresholds', s)


if __name__ == '__main__':
    print('推理引擎：', analyzer.engine_status())
    unittest.main(verbosity=2)
