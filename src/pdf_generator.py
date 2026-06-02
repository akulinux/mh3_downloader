"""
PDF生成器模块 - 将下载的图片合并为PDF文件
"""

import os
from PIL import Image
from src.utils import log
import img2pdf

class PDFGenerator:
    """PDF生成器类"""
    
    def __init__(self, output_dir):
        self.output_dir = output_dir
    
    def create_pdf(self, image_paths, output_filename):
        """将图片列表合并为PDF文件"""
        if not image_paths:
            log('ERROR', '图片列表为空，无法生成PDF')
            return False
        
        os.makedirs(self.output_dir, exist_ok=True)
        output_path = os.path.join(self.output_dir, output_filename)
        if not output_path.endswith('.pdf'):
            output_path += '.pdf'
        
        log('INFO', f'开始生成PDF: {output_filename}')
        log('DEBUG', f'图片数量: {len(image_paths)}')
        
        success = self._create_pdf_with_img2pdf(image_paths, output_path)
        if not success:
            log('WARNING', 'img2pdf失败，尝试使用Pillow...')
            success = self._create_pdf_with_pillow(image_paths, output_path)
        
        if success:
            log('SUCCESS', f'PDF生成成功: {output_path}')
            return True
        else:
            log('ERROR', 'PDF生成失败')
            return False
    
    def _create_pdf_with_img2pdf(self, image_paths, output_path):
        try:
            with Image.open(image_paths[0]) as img:
                width, height = img.size
                log('DEBUG', f'图片尺寸: {width}x{height}')
            with open(output_path, "wb") as f:
                f.write(img2pdf.convert(image_paths))
            return True
        except Exception as e:
            log('ERROR', f'img2pdf生成失败: {str(e)}')
            return False
    
    def _create_pdf_with_pillow(self, image_paths, output_path):
        try:
            images = []
            for img_path in image_paths:
                img = Image.open(img_path)
                if img.mode != 'RGB':
                    img = img.convert('RGB')
                images.append(img)
            if not images:
                return False
            images[0].save(output_path, save_all=True, append_images=images[1:], resolution=200.0)
            return True
        except Exception as e:
            log('ERROR', f'Pillow生成失败: {str(e)}')
            return False
    
    def cleanup_images(self, image_paths):
        for img_path in image_paths:
            try:
                if os.path.exists(img_path):
                    os.remove(img_path)
            except Exception as e:
                log('WARNING', f'删除文件失败: {img_path}, 错误: {str(e)}')
