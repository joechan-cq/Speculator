import re
import numpy as np
import json
from rapidocr import RapidOCR, EngineType, LangDet, ModelType, OCRVersion, LangRec

# 创建RapidOCR引擎（全局变量，避免重复初始化）
engine = RapidOCR(
    params={
        "Global.max_side_len": 2400,
        "Det.thresh": 0.5,
        "Det.box_thresh": 0.2,
        "Det.unclip_ratio": 1.5,
        "Det.use_dilation": False,
        "Det.engine_type": EngineType.ONNXRUNTIME,
        "Det.lang_type": LangDet.CH,
        "Det.model_type": ModelType.MOBILE,
        "Det.ocr_version": OCRVersion.PPOCRV4,
        "Rec.engine_type": EngineType.ONNXRUNTIME,
        "Rec.lang_type": LangRec.CH,
        "Rec.model_type": ModelType.MOBILE,
        "Rec.ocr_version": OCRVersion.PPOCRV4,
    }
)

# OCR 常见混淆字符集，O(1) 查找
_OCR_CONFUSIONS = [
    {'l', 'i', '1', 'I'},
    {'0', 'o', 'O', 'Q', 'D', 'c', 'C'},
    {'2', 'z', 'Z'},
    {'5', 's', 'S'},
    {'q', 'g'},
    {'v', 'u'},
    {'V', 'U'},
    {'8', 'B'},
    {'9', 'q'},
]

def _is_normal_case(word):
    return word.islower() or word.istitle()

# 大小写字形高度相似的字符（大写形式），OCR 容易将小写误识为大写
# 对应用户给出的字符对：w/W, p/P, v/V, u/U, o/O, s/S, k/K, z/Z, x/X, c/C
_CASE_AMBIGUOUS_UPPER = frozenset('WPVUOSKZXC')

def _fix_case(word):
    """
    仅针对视觉上大小写难以区分的字符集，将可疑的大写还原为小写。
    不处理其他字符，避免误改有意为之的大写（如专有名词首字母）。
    """
    if word.islower() or word.isupper() or word.istitle():
        return word
    first_is_upper = word[0].isupper()
    result = []
    changed = False
    for i, c in enumerate(word):
        # 跳过首字母（若首字母本身是大写，视为合法的 Title Case 首字母）
        if c in _CASE_AMBIGUOUS_UPPER and (i > 0 or not first_is_upper):
            result.append(c.lower())
            changed = True
        else:
            result.append(c)
    if not changed:
        return word
    normalized = ''.join(result)
    print(f"[casefix] {word!r} -> {normalized!r}")
    return normalized

def _correct_word(word):
    # 全大写（股票代码/缩写）、长度≤2、无字母（纯数字）直接跳过
    if word.isupper() or len(word) <= 2 or not any(c.isalpha() for c in word):
        return word
    # 大小写正常无需修正
    if _is_normal_case(word):
        return word
    # 先尝试纯大小写修正（w/W、p/P 等视觉相似导致的大小写错误）
    case_fixed = _fix_case(word)
    if case_fixed != word:
        return case_fixed
    return word

# 数字语境混淆修正：仅限这 3 组（字母→数字方向）
_CHAR_TO_DIGIT = {
    'o': '0', 'O': '0', 'D': '0',
    'l': '1', 'I': '1',
    'z': '2', 'Z': '2',
}
_CHAR_TO_DIGIT_TABLE = str.maketrans(_CHAR_TO_DIGIT)
# 匹配整串 text：货币符号开头，或带小数点的纯数字串；超过 8 位不检查
_NUMERIC_RE = re.compile(
    r'^[$¥][0-9oODlIzZsS]+(\.[0-9oODlIzZsS]*)?$'
    r'|^[0-9oODlIzZsS]+\.[0-9oODlIzZsS]+$'
)

def _correct_numeric_text(text):
    if len(text) > 8 or not _NUMERIC_RE.match(text):
        return text
    result = text.translate(_CHAR_TO_DIGIT_TABLE)
    if result != text:
        print(f"[numeric] {text!r} -> {result!r}")
    return result

def correct_text(text):
    tokens = text.split(' ')
    return ' '.join(
        re.sub(r'[A-Za-z0-9]+', lambda m: _correct_word(m.group()), token)
        for token in tokens
    )

def merge_same_line(ocr_results, 
                    vertical_ratio=0.3,      # 垂直方向容差（行高倍数）
                    height_ratio_thresh=0.33, # 高度差异阈值（行高倍数），英文字母四线格，一格就是0.33
                    horizontal_ratio=0.3):   # 水平间距容差（行高倍数）
    
    if not ocr_results:
        return []
    
    # 1. 按 X 坐标从左到右排序
    sorted_results = sorted(ocr_results, key=lambda x: x["box"][0])
    
    # 行记录结构：{'boxes': [], 'avg_center_y': float, 'max_h': float, 'last_box': box}
    lines = []
    
    for curr in sorted_results:
        l, t, r, b = curr["box"]
        curr_h = b - t
        curr_center_y = (t + b) / 2.0
        
        best_line_idx = -1
        best_dist = float('inf')
        
        # 遍历所有现有行，找到能放入的行
        for idx, line in enumerate(lines):
            # 获取该行的统计信息
            line_avg_y = line['avg_center_y']
            line_max_h = line['max_h']
            last_box = line['last_box']
            last_l, last_t, last_r, last_b = last_box["box"]
            last_h = last_b - last_t
            
            # 条件1：垂直距离判断（中心点距离）
            dist_y = abs(curr_center_y - line_avg_y)
            if dist_y > line_max_h * vertical_ratio:
                continue
            
            # 条件2：高度差异判断
            height_diff = abs(last_h - curr_h) / max(last_h, curr_h)
            if height_diff > height_ratio_thresh:
                continue
            
            # 条件3：水平距离判断（不能太远）
            gap = l - last_r
            if gap > max(last_h, curr_h) * horizontal_ratio:
                continue
            
            # 选择垂直距离最近的行
            if dist_y < best_dist:
                best_dist = dist_y
                best_line_idx = idx
        
        # 如果找到合适的行，加入该行
        if best_line_idx != -1:
            line = lines[best_line_idx]
            line['boxes'].append(curr)
            # 更新统计信息
            n = len(line['boxes'])
            line['avg_center_y'] = (line['avg_center_y'] * (n-1) + curr_center_y) / n
            line['max_h'] = max(line['max_h'], curr_h)
            line['last_box'] = curr
        else:
            # 创建新行
            lines.append({
                'boxes': [curr],
                'avg_center_y': curr_center_y,
                'max_h': curr_h,
                'last_box': curr
            })
    
    # 2. 合并每行的文本框
    merged_results = []
    for line in lines:
        boxes = line['boxes']
        # 按 X 坐标排序（确保从左到右）
        boxes.sort(key=lambda x: x["box"][0])
        
        # 合并文本和边界框
        combined_text = " ".join([b["text"] for b in boxes])
        combined_score = sum(b["score"] for b in boxes) / len(boxes)
        
        all_boxes = [b["box"] for b in boxes]
        min_x = min(b[0] for b in all_boxes)
        min_y = min(b[1] for b in all_boxes)
        max_x = max(b[2] for b in all_boxes)
        max_y = max(b[3] for b in all_boxes)
        
        merged_results.append({
            "text": combined_text,
            "score": combined_score,
            "box": [min_x, min_y, max_x, max_y]
        })
    
    return merged_results

def perform_ocr(img_content, threshold=0.5):
    """
    执行OCR识别

    Args:
        img_content: 图片内容，可以是str（文件路径）、np.ndarray、bytes或Path
        threshold: 置信度阈值

    Returns:
        tuple: (识别结果列表, 是否发生了英文/数字修正)
               结果列表每个元素包含text、score和box
    """
    # 执行OCR
    result = engine(img_content, use_det=True, use_rec=True, use_cls=False, text_score=threshold)

    # 整理识别结果
    ocr_results = []
    has_corrections = False
    if result:
        # 遍历识别结果
        for text, score, box in zip(result.txts, result.scores, result.boxes):
            if score >= threshold:
                original_text = text
                text = _correct_numeric_text(text)
                try:
                    text = correct_text(text)
                except Exception as e:
                    print(f"[correct] {text!r} -> {e!r}")
                if text != original_text:
                    has_corrections = True
                # 计算边界框的l, t, r, b
                points = np.array(box, dtype=np.int32)
                l = min(points[:, 0])
                t = min(points[:, 1])
                r = max(points[:, 0])
                b = max(points[:, 1])
                ocr_results.append({
                    "text": text,
                    "score": float(score),
                    "box": [int(l), int(t), int(r), int(b)]
                })
        ocr_results = merge_same_line(ocr_results)
        # 按文本框top值升序排序，保持从上到下的顺序
        ocr_results.sort(key=lambda x: x["box"][1])

    return ocr_results, has_corrections

if __name__ == "__main__":
    # 测试代码：输入图片路径，输出识别结果
    import argparse
    import cv2
    from PIL import Image, ImageDraw, ImageFont
    import os
    
    parser = argparse.ArgumentParser(description='OCR with RapidOCR')
    parser.add_argument('--image', type=str, required=True, help='Path to the image for text recognition')
    parser.add_argument('--threshold', type=float, default=0.5, help='Confidence threshold for OCR results')
    parser.add_argument('--output', type=str, help='Path to save the output image with bounding boxes')
    args = parser.parse_args()
    
    # 执行OCR
    results, _ = perform_ocr(args.image, args.threshold)
    
    # 打印识别结果
    print("OCR Results:")
    print(json.dumps(results, ensure_ascii=False, indent=2))
    
    # 如果指定了输出路径，生成结果图
    if args.output:
        # 加载原图
        img = cv2.imread(args.image)
        if img is None:
            print(f"Error: Could not load image from {args.image}")
        else:
            # 尝试加载中文字体
            font_paths = [
                "/System/Library/Fonts/PingFang.ttc",  # macOS默认中文字体
                "/System/Library/Fonts/STHeiti Light.ttc",  # 黑体
                "/System/Library/Fonts/SimHei.ttf",  # 黑体
                "/System/Library/Fonts/STSong.ttf",  # 宋体
            ]
            font = None
            for path in font_paths:
                if os.path.exists(path):
                    try:
                        font = ImageFont.truetype(path, 12)
                        break
                    except Exception as e:
                        continue
            if font is None:
                font = ImageFont.load_default()
            
            # 绘制边界框
            for item in results:
                box = item["box"]
                l, t, r, b = box
                cv2.rectangle(img, (l, t), (r, b), (0, 255, 0), 2)
            
            # 使用PIL绘制中文文字
            img_pil = Image.fromarray(cv2.cvtColor(img, cv2.COLOR_BGR2RGB))
            draw = ImageDraw.Draw(img_pil)
            
            for item in results:
                text = item["text"]
                l, t, r, b = item["box"]
                draw.text((l, max(25, t-10)), text, font=font, fill=(255, 0, 0))
            
            # 转换回OpenCV格式并保存
            img = cv2.cvtColor(np.array(img_pil), cv2.COLOR_RGB2BGR)
            cv2.imwrite(args.output, img)
            print(f"Output image saved to {args.output}")