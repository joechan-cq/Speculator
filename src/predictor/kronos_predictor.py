"""
Kronos K 线预测器
"""
import pandas as pd
from typing import Optional
from pathlib import Path
import sys
from .models import PredictionResult

# 添加 Kronos 模型路径（项目根目录下的 Kronos 文件夹）
KRONOS_PATH = Path(__file__).parent.parent.parent / "Kronos"
if KRONOS_PATH.exists():
    sys.path.insert(0, str(KRONOS_PATH))
    print(f"✓ 添加 Kronos 路径：{KRONOS_PATH}")

from src.monitor import get_predictor_logger

try:
    from model import Kronos, KronosTokenizer, KronosPredictor
    KRONOS_AVAILABLE = True
except ImportError as e:
    KRONOS_AVAILABLE = False
    print(f"⚠️  Kronos 导入失败：{e}")

# 获取日志记录器
logger = get_predictor_logger()

# 模型本地存储目录（项目根目录下的 hub_models 文件夹）
HUB_MODELS_DIR = Path(__file__).parent.parent.parent / "hub_models"


def _ensure_local_model(model_id: str) -> Path:
    """确保模型已下载到 hub_models 目录，返回本地路径。

    若 model_id 本身已是本地路径则直接返回，不尝试下载。
    """
    # 已经是本地路径，直接返回
    candidate = Path(model_id)
    if candidate.is_absolute() and candidate.exists():
        return candidate

    local_path = HUB_MODELS_DIR / model_id.replace("/", "--")
    if not local_path.exists() or not any(local_path.iterdir()):
        from huggingface_hub import snapshot_download
        logger.info(f"正在下载模型 {model_id} 到 {local_path} ...")
        snapshot_download(repo_id=model_id, local_dir=str(local_path))
        logger.info(f"模型 {model_id} 下载完成")
    return local_path


class KlinePredictor:
    """K 线预测器"""

    def __init__(self, model_name: str = "NeoQuasar/Kronos-small"):
        """
        初始化预测器

        Args:
            model_name: 模型名称（Hugging Face repo_id，如 'NeoQuasar/Kronos-small'）
        """
        if not KRONOS_AVAILABLE:
            raise ImportError(
                "Kronos 模型未安装。请运行：pip install torch transformers huggingface_hub"
            )

        logger.debug(f"初始化 K 线预测器，模型：{model_name}")

        self.model_name = model_name
        self.tokenizer = None
        self.model = None
        self.predictor = None
        self.max_context = None  # 将在 _load_model 中根据模型设置

        self._load_model()

    def _load_model(self):
        """加载模型和分词器（始终从 hub_models 目录加载）"""
        try:
            # 根据模型选择对应的 tokenizer
            if "mini" in self.model_name.lower():
                tokenizer_name = "NeoQuasar/Kronos-Tokenizer-2k"
                self.max_context = 2048
            else:
                tokenizer_name = "NeoQuasar/Kronos-Tokenizer-base"
                self.max_context = 512

            logger.debug("正在加载分词器...")
            tokenizer_path = _ensure_local_model(tokenizer_name)
            self.tokenizer = KronosTokenizer.from_pretrained(str(tokenizer_path))
            logger.debug(f"分词器加载成功：{tokenizer_path}")

            logger.debug(f"正在加载模型：{self.model_name}...")
            model_path = _ensure_local_model(self.model_name)
            self.model = Kronos.from_pretrained(str(model_path))
            logger.debug(f"模型加载成功：{model_path}")

            # 创建预测器
            self.predictor = KronosPredictor(
                self.model,
                self.tokenizer,
                max_context=self.max_context
            )
            logger.debug("预测器初始化完成")
            
        except Exception as e:
            logger.error(f"模型加载失败：{e}", exc_info=True)
            raise
    
    def predict(
        self,
        df: pd.DataFrame,
        pred_len: int = 60,
        temperature: float = 1.0,
        top_p: float = 0.9,
        sample_count: int = 1
    ) -> 'PredictionResult':
        """
        预测未来 K 线
        
        Args:
            df: 历史 K 线数据（必须包含 open/high/low/close，可选 volume/amount）
            pred_len: 预测长度（K 线数量）
            temperature: 采样温度（越高越随机）
            top_p: Nucleus sampling 概率
            sample_count: 采样路径数量（取平均）
            
        Returns:
            PredictionResult: 预测结果
        """

        if not self.predictor:
            raise ValueError("模型未加载")
        if not self.max_context:
            raise ValueError("模型未加载")
        
        logger.debug(f"开始预测，历史数据：{len(df)} 条，预测长度：{pred_len}")
        
        # 验证输入数据
        self._validate_dataframe(df)
        
        # 检查上下文长度
        if len(df) > self.max_context:
            logger.warning(
                f"历史数据长度 {len(df)} 超过最大上下文 {self.max_context}，将自动截断"
            )
            df = df.iloc[-self.max_context:].copy()
        
        # 准备时间戳（Kronos 需要 Series，不是 DatetimeIndex）
        x_timestamp = pd.Series(df.index)
        y_timestamp = pd.Series(pd.date_range(
            start=x_timestamp.iloc[-1] + pd.Timedelta(days=1),
            periods=pred_len,
            freq='1D'
        ))
        
        # 准备数据
        required_cols = ['open', 'high', 'low', 'close']
        input_df = df[required_cols].copy()
        
        # 添加可选列（如果存在）
        for col in ['volume', 'amount']:
            if col in df.columns:
                input_df[col] = df[col]
        
        try:
            # 生成预测
            logger.debug("正在生成预测...")
            pred_df = self.predictor.predict(
                df=input_df,
                x_timestamp=x_timestamp,
                y_timestamp=y_timestamp,
                pred_len=pred_len,
                T=temperature,
                top_p=top_p,
                sample_count=sample_count
            )
            
            logger.debug(f"预测完成，生成 {len(pred_df)} 条预测数据")
            
            # 创建预测结果
            result = PredictionResult(
                df=pred_df,
                stock_code="unknown",
                stock_name="unknown",
                model_name=self.model_name,
                lookback=len(df),
                pred_len=pred_len
            )
            
            return result
            
        except Exception as e:
            logger.error(f"预测失败：{e}", exc_info=True)
            raise
    
    def _validate_dataframe(self, df: pd.DataFrame):
        """验证 DataFrame 格式"""
        if df.empty:
            raise ValueError("输入数据为空")
        
        required_cols = ['open', 'high', 'low', 'close']
        missing_cols = [col for col in required_cols if col not in df.columns]
        
        if missing_cols:
            raise ValueError(f"缺少必需列：{missing_cols}")
        
        if not isinstance(df.index, pd.DatetimeIndex):
            raise ValueError("索引必须是 DatetimeIndex")
    
    def _generate_future_timestamps(
        self,
        last_timestamp: pd.Timestamp,
        pred_len: int,
        freq: Optional[str]
    ) -> pd.Series:
        """生成未来时间戳"""
        if freq is None:
            # 如果没有频率信息，默认使用 1 天
            freq = '1D'
            logger.warning("数据没有频率信息，默认使用 1 天")
        
        y_timestamp = pd.date_range(
            start=last_timestamp + pd.Timedelta(freq),
            periods=pred_len,
            freq=freq
        )
        
        return pd.Series(y_timestamp)


def create_predictor(model_name: str = "NeoQuasar/Kronos-small") -> KlinePredictor:
    """
    创建预测器的工厂函数
    
    Args:
        model_name: 模型名称
        
    Returns:
        KlinePredictor: 预测器实例
    """
    return KlinePredictor(model_name=model_name)
