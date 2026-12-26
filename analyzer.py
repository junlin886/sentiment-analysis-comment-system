# -*- coding: utf-8 -*-
"""情感分析核心模块（智能功能）。

设计：双通道融合
  通道 A：SnowNLP 朴素贝叶斯情感模型（商品评论语料训练），输出 0~1 正向概率
  通道 B：自研情感词典 + 否定词 / 程度副词规则，输出 0~1 正向分
  融合：加权求和；若某通道不可用则自动降级，保证完全离线也能演示

关键词：jieba TF-IDF（带权重），缺失时降级为词频统计
所有第三方库均为可选依赖，import 失败不影响主流程。
兼容 Python 3.8。
"""
import re
import math
from collections import Counter

import config

try:
    import jieba
    import jieba.analyse
    HAS_JIEBA = True
except Exception:
    HAS_JIEBA = False

try:
    from snownlp import SnowNLP
    HAS_SNOWNLP = True
except Exception:
    HAS_SNOWNLP = False


# ---------------------------------------------------------------- 词典
POSITIVE_WORDS = {
    '好': 1.2, '很好': 1.6, '不错': 1.3, '棒': 1.5, '赞': 1.4, '满意': 1.5,
    '喜欢': 1.4, '推荐': 1.4, '优秀': 1.6, '完美': 1.8, '惊喜': 1.5,
    '舒服': 1.2, '新鲜': 1.2, '美味': 1.5, '好吃': 1.5, '干净': 1.2,
    '整洁': 1.2, '迅速': 1.2, '及时': 1.1, '贴心': 1.4, '热情': 1.3,
    '耐心': 1.2, '专业': 1.2, '划算': 1.3, '实惠': 1.3, '超值': 1.6,
    '方便': 1.1, '流畅': 1.2, '清晰': 1.1, '精致': 1.3, '漂亮': 1.3,
    '可爱': 1.2, '好评': 1.6, '回购': 1.4, '再来': 1.2, '值得': 1.4,
    '惊艳': 1.7, '靠谱': 1.4, '给力': 1.4, '开心': 1.5, '感动': 1.5,
    '感谢': 1.2, '物美价廉': 1.8, '周到': 1.3, '质量保证': 1.6,
    '性价比高': 1.6, '物有所值': 1.5, '解决': 0.8, '清晰易懂': 1.2,
}

NEGATIVE_WORDS = {
    '差': 1.5, '很差': 1.8, '烂': 1.8, '糟糕': 1.7, '失望': 1.6,
    '不满': 1.5, '讨厌': 1.5, '难吃': 1.8, '恶心': 1.8, '太贵': 1.5,
    '很慢': 1.6, '慢': 1.0, '迟到': 1.3, '劣质': 1.7, '假货': 1.8,
    '破损': 1.5, '脏': 1.4, '吵': 1.2, '冷漠': 1.5, '态度差': 1.8,
    '恶劣': 1.8, '敷衍': 1.5, '投诉': 1.5, '退款': 1.3, '退货': 1.2,
    '坑': 1.5, '骗': 1.8, '忽悠': 1.6, '卡顿': 1.4, '闪退': 1.5,
    'bug': 1.3, '崩溃': 1.6, '故障': 1.4, '缺点': 1.0, '一般': 0.8,
    '凑合': 0.9, '不推荐': 1.7, '浪费': 1.5, '后悔': 1.6, '烦': 1.3,
    '生气': 1.5, '差评': 1.7, '踩雷': 1.7, '翻车': 1.6, '漏发': 1.4,
    '错发': 1.4, '等太久': 1.5, '不好': 1.5, '不行': 1.5, '不好用': 1.7,
    '失望透顶': 2.0, '再也不来': 1.8, '不会再买': 1.8, '有问题': 1.2,
}

NEGATIONS = {
    '不', '没', '没有', '无', '非', '别', '莫', '勿', '不是', '并不',
    '不太', '不是很', '不算', '谈不上', '算不上', '毫无', '从不', '从未',
    '不够', '未', '并不算', '没什么',
}

DEGREE_WORDS = {
    '非常': 1.8, '特别': 1.7, '极其': 2.0, '超级': 1.8, '太': 1.5,
    '很': 1.4, '十分': 1.6, '相当': 1.4, '最': 1.7, '真的': 1.3,
    '确实': 1.2, '有点': 0.6, '有些': 0.7, '稍微': 0.6, '略': 0.6,
    '比较': 1.1, '还算': 0.8, '一点': 0.6, '略显': 0.6, '格外': 1.5,
}

EMOJI_MAP = {
    '\U0001F60A': '开心 满意', '\U0001F60D': '喜欢 好评', '\U0001F44D': '好评 推荐',
    '\u2764\uFE0F': '喜欢', '\U0001F970': '满意', '\U0001F600': '开心',
    '\U0001F602': '开心', '\U0001F929': '惊喜',
    '\U0001F621': '生气 差评', '\U0001F620': '生气 差评', '\U0001F44E': '差评 不推荐',
    '\U0001F61E': '失望', '\U0001F62D': '失望', '\U0001F494': '失望',
    '\U0001F92C': '生气 差评',
    '[微笑]': '满意', '[赞]': '好评', '[生气]': '生气 差评', '[踩]': '差评',
}

STOPWORDS = set(
    '的 了 是 在 我 有 和 就 不 人 都 一 一个 上 也 很 到 说 要 去 你 会 着 没有 '
    '看 好 自己 这 那 与 及 或 但 而 且 把 被 给 从 对 为 以 之 其 这个 那个 '
    '今天 下午 点 下单 到货 包装 纸盒 时候 一下 还是 感觉 觉得 可以 东西 '
    'the a an is are was were and or but of to in it this that for with'.split()
)


def _external_lexicon():
    """读取后台维护的自定义词典；数据库未初始化时静默忽略。"""
    extra = {}
    try:
        import database
        rows = database.query('SELECT word, polarity, weight FROM sentiment_lexicon')
        for r in rows:
            extra[r['word']] = (int(r['polarity']), float(r['weight']))
    except Exception:
        pass
    return extra


def preprocess(text):
    """表情符号转情绪词，去除多余空白与控制字符。"""
    s = (text or '').strip()
    for emoji, words in EMOJI_MAP.items():
        if emoji in s:
            s = s.replace(emoji, ' ' + words + ' ')
    s = re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f]', '', s)
    s = re.sub(r'\s+', ' ', s).strip()
    return s


def build_lexicon(extra):
    """合并内置正向 / 负向词典与后台自定义词，统一成 {词: (极性, 权重)}。"""
    lex = {}
    for w, weight in POSITIVE_WORDS.items():
        lex[w] = (1, weight)
        lex[w.lower()] = (1, weight)
    for w, weight in NEGATIVE_WORDS.items():
        lex[w] = (-1, weight)
        lex[w.lower()] = (-1, weight)
    for w, item in (extra or {}).items():
        lex[w] = (int(item[0]), float(item[1]))
    return lex


def atomic_tokens(tokens, lex):
    """把 jieba 切出的复合词（如「态度恶劣」「太差」）二次拆成词典原子词。

    最长优先、不重叠匹配；同时拆出否定词、程度副词与停用词，
    保证「前 3 词修饰窗口」能正确识别否定与程度。
    """
    vocab = set(lex) | NEGATIONS | set(DEGREE_WORDS) | STOPWORDS
    keys = sorted(vocab, key=lambda x: (-len(x), x))
    index = {}
    for w in keys:
        index.setdefault(w[0], []).append(w)
    result = []
    for token in tokens:
        if token in vocab or token.lower() in vocab:
            result.append(token)
            continue
        buf = ''
        i = 0
        while i < len(token):
            hit = None
            for w in index.get(token[i], []):
                if token.startswith(w, i):
                    hit = w
                    break
            if hit:
                if buf:
                    result.append(buf)
                    buf = ''
                result.append(hit)
                i += len(hit)
            else:
                buf += token[i]
                i += 1
        if buf:
            result.append(buf)
    return result


def ngram_tokens(text):
    """无 jieba 时用于关键词提取的二元切分。"""
    out = []
    for chunk in re.findall(r'[\u4e00-\u9fff]+|[a-zA-Z]+|\d+', text):
        if len(chunk) <= 2 or not re.match(r'^[\u4e00-\u9fff]+$', chunk):
            out.append(chunk)
        else:
            out.extend(chunk[i:i + 2] for i in range(len(chunk) - 1))
    return out


def tokenize(text, extra_keys=None):
    """优先 jieba 精确分词；缺失时按中文串 / 英文词 / 数字粗切，由 atomic_tokens 二次拆分。"""
    if HAS_JIEBA:
        return [w for w in jieba.lcut(text) if w.strip()]
    return re.findall(r'[\u4e00-\u9fff]+|[a-zA-Z]+|\d+|[^\s]', text)


def lexicon_score(text):
    """词典通道：情感词 + 前窗口否定词 / 程度副词规则。

    返回 (正向分 0~1, 命中词数, 命中明细)
    """
    extra = _external_lexicon()
    lex = build_lexicon(extra)
    tokens = atomic_tokens(tokenize(text), lex)
    total = 0.0
    hits = []

    for i, word in enumerate(tokens):
        entry = lex.get(word) or lex.get(word.lower())
        if not entry:
            continue
        polarity, weight = entry

        # 前 3 个词构成修饰窗口
        window = tokens[max(0, i - 3):i]
        degree = 1.0
        negate = False
        for w in window:
            if w in DEGREE_WORDS:
                degree *= DEGREE_WORDS[w]
            if w in NEGATIONS:
                negate = not negate
        val = polarity * weight * degree
        if negate:
            val = -val * 0.9          # 否定翻转并轻微衰减
        total += val
        hits.append({'word': word, 'value': round(val, 3),
                     'negated': negate, 'degree': round(degree, 2)})

    # tanh 压缩到 0~1，避免长文本分数爆掉
    score = 0.5 + 0.5 * math.tanh(total / 2.2)
    return score, len(hits), hits


def snownlp_score(text):
    """SnowNLP 通道，返回 0~1；库缺失或异常返回 None。"""
    if not HAS_SNOWNLP:
        return None
    try:
        return float(SnowNLP(text).sentiments)
    except Exception:
        return None


def classify(score):
    if score >= config.POS_THRESHOLD:
        return '正面'
    if score <= config.NEG_THRESHOLD:
        return '负面'
    return '中性'


def confidence_of(score, label, hit_count):
    """置信度：离判定边界越远越自信；词典未命中时适度下调。"""
    if label == '正面':
        d = (score - config.POS_THRESHOLD) / (1.0 - config.POS_THRESHOLD)
    elif label == '负面':
        d = (config.NEG_THRESHOLD - score) / config.NEG_THRESHOLD
    else:
        d = 1.0 - abs(score - 0.5) / ((config.POS_THRESHOLD - config.NEG_THRESHOLD) / 2.0)
    d = max(0.0, min(1.0, d))
    conf = 0.55 + 0.44 * d
    if hit_count == 0:
        conf *= 0.92
    return round(conf, 4)


def probabilities(score):
    """三分类伪概率：按与三个情感中心的距离做 softmax。"""
    centers = {'positive': 1.0, 'neutral': 0.5, 'negative': 0.0}
    logits = {}
    for k, c in centers.items():
        logits[k] = 3.2 * (1.0 - abs(score - c))
    m = max(logits.values())
    exps = dict((k, math.exp(v - m)) for k, v in logits.items())
    s = sum(exps.values())
    return dict((k, round(v / s, 4)) for k, v in exps.items())


def extract_keywords(text, topk=None):
    """jieba TF-IDF 关键词（带权重），返回 [(词, 权重), ...]。"""
    topk = topk or config.TOP_K
    if HAS_JIEBA:
        try:
            pairs = jieba.analyse.extract_tags(text, topK=topk, withWeight=True)
            result = [(w, round(float(weight), 4)) for w, weight in pairs if w.strip()]
            if result:
                return result
        except Exception:
            pass
    tokens = [w for w in ngram_tokens(text)
              if len(w) >= 2 and w not in STOPWORDS and not w.isdigit()]
    counter = Counter(tokens)
    if not counter:
        return []
    top = counter.most_common(topk)
    mx = float(top[0][1])
    return [(w, round(c / mx, 4)) for w, c in top]


def analyze(text):
    """对外主接口：输入评论文本，输出完整分析结果 dict。"""
    clean = preprocess(text)
    if not clean:
        raise ValueError('评论内容不能为空')
    if len(clean) > config.MAX_TEXT_LENGTH:
        clean = clean[:config.MAX_TEXT_LENGTH]

    lex_score, hit_count, hits = lexicon_score(clean)
    snow = snownlp_score(clean)

    if snow is not None and hit_count > 0:
        score = config.W_LEXICON * lex_score + config.W_SNOWNLP * snow
        channel = 'fusion'
    elif snow is not None:
        # 词典完全没命中：多为客观陈述。SnowNLP 在商品评论语料上对这类句子
        # 容易给出极端低分（实测 0.014），因此强制回归中性先验，只保留轻微倾向。
        score = 0.5 + (snow - 0.5) * 0.12
        channel = 'neutral_prior'
    else:
        score = lex_score
        channel = 'lexicon_only'

    score = round(max(0.0, min(1.0, score)), 4)
    label = classify(score)
    probs = probabilities(score)
    version = 'SnowNLP+Lexicon-v1.0' if snow is not None else 'LexiconOnly-v1.0'

    return {
        'text': clean,
        'sentiment': label,
        'score': score,
        'confidence': confidence_of(score, label, hit_count),
        'prob_positive': probs['positive'],
        'prob_neutral': probs['neutral'],
        'prob_negative': probs['negative'],
        'keywords': extract_keywords(clean),
        'model_version': version,
        'detail': {
            'channel': channel,
            'lexicon_score': round(lex_score, 4),
            'snownlp_score': None if snow is None else round(snow, 4),
            'lexicon_hits': hits,
            'has_jieba': HAS_JIEBA,
            'has_snownlp': HAS_SNOWNLP,
        },
    }


def engine_status():
    """给后台管理页展示当前推理引擎状态。"""
    return {
        'jieba': HAS_JIEBA,
        'snownlp': HAS_SNOWNLP,
        'version': 'SnowNLP+Lexicon-v1.0' if HAS_SNOWNLP else 'LexiconOnly-v1.0',
        'weights': {'snownlp': config.W_SNOWNLP, 'lexicon': config.W_LEXICON},
        'thresholds': {'positive': config.POS_THRESHOLD, 'negative': config.NEG_THRESHOLD},
    }


if __name__ == '__main__':
    # 命令行快速验证：python analyzer.py "这家店服务很好"
    import sys
    import json
    sample = sys.argv[1] if len(sys.argv) > 1 else '这家店的服务态度真的很好，菜品也很新鲜，下次还会再来！'
    print(json.dumps(analyze(sample), ensure_ascii=False, indent=2))
