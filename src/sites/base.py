"""
网站适配器基类 - 定义统一接口
所有网站适配器必须继承此基类并实现 download 方法
"""

from abc import ABC, abstractmethod


class BaseSite(ABC):
    """网站适配器基类"""

    SITE_KEYWORDS = []

    @classmethod
    def can_handle(cls, url):
        """判断是否能处理该URL"""
        url_lower = url.lower()
        return any(keyword in url_lower for keyword in cls.SITE_KEYWORDS)

    @abstractmethod
    def download(self, url, output_dir=None):
        """
        下载指定URL的内容

        Returns:
            dict: {
                'success': bool,
                'title': str,
                'output_path': str,
                'page_count': int,
                'file_size': int,
                'message': str,
            }
        """
        pass

    @abstractmethod
    def detect_url_type(self, url):
        """检测URL类型: 'chapter' | 'catalog' | 'unknown'"""
        pass

    def search(self, keyword, output_dir=None):
        """按关键词搜索漫画并下载（可选实现）"""
        return {
            'success': False, 'title': keyword, 'output_path': '',
            'page_count': 0, 'file_size': 0,
            'message': '该适配器暂不支持搜索功能',
        }


# 自动注册机制
_REGISTRY = []
_REGISTRY_LOADED = False


def register_site(site_class):
    """注册网站适配器"""
    _REGISTRY.append(site_class)
    return site_class


def _ensure_registry():
    """确保所有适配器已注册"""
    global _REGISTRY_LOADED
    if not _REGISTRY_LOADED:
        _REGISTRY_LOADED = True
        from src.sites.dzmanga import DzMangaSite
        from src.sites.wujinhtbk import WuJinSite
        from src.sites.comic18 import Comic18Site


def get_site_for_url(url):
    """根据URL自动匹配网站适配器"""
    _ensure_registry()
    for site_class in _REGISTRY:
        if site_class.can_handle(url):
            return site_class()
    return None


def list_supported_sites():
    """列出所有已注册的网站适配器"""
    _ensure_registry()
    return [(cls.__name__, cls.SITE_KEYWORDS) for cls in _REGISTRY]
