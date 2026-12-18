'use client';

import { useEffect, useState } from 'react';
import { mediaUrl } from '@/lib/api';

interface GalleryImage { file_path: string; is_main: boolean; alt: string }

export default function ProductGallery({ images, productName }: { images: GalleryImage[]; productName: string }) {
  const [active, setActive] = useState(0);
  const [zoomed, setZoomed] = useState(false);
  const current = images[active];
  useEffect(() => {
    if (!zoomed) return;
    function close(event: KeyboardEvent) { if (event.key === 'Escape') setZoomed(false); }
    window.addEventListener('keydown', close);
    return () => window.removeEventListener('keydown', close);
  }, [zoomed]);
  if (!images.length) return <div className="product-gallery"><div className="product-gallery__main"><span className="image-placeholder">JC</span></div></div>;
  return <>
    <div className="product-gallery">
      <button className="product-gallery__main product-gallery__zoom" onClick={() => setZoomed(true)} aria-label="Увеличить фото товара">
        <img src={mediaUrl(current.file_path)} alt={current.alt || productName} width="900" height="900" />
        <span className="zoom-hint">Увеличить фото ↗</span>
      </button>
      {images.length > 1 && <div className="product-gallery__thumbs">
        {images.map((image, index) => <button type="button" className={index === active ? 'gallery-thumb is-active' : 'gallery-thumb'} key={image.file_path + index} onClick={() => setActive(index)} aria-label={'Фото ' + (index + 1)}>
          <img src={mediaUrl(image.file_path)} alt={image.alt || productName} width="100" height="100" loading="lazy" />
        </button>)}
      </div>}
    </div>
    {zoomed && <div className="gallery-lightbox" role="dialog" aria-modal="true" aria-label="Увеличенное фото товара" onClick={() => setZoomed(false)}>
      <button type="button" className="gallery-lightbox__close" onClick={() => setZoomed(false)} aria-label="Закрыть">×</button>
      <img src={mediaUrl(current.file_path)} alt={current.alt || productName} width="1400" height="1400" onClick={event => event.stopPropagation()} />
    </div>}
  </>;
}
