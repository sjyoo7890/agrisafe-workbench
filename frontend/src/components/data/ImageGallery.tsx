import React from 'react';
import { Image, Row, Col, Tag, Typography } from 'antd';

interface GalleryImage {
  url: string;
  label?: string;
  filename: string;
}

interface ImageGalleryProps {
  images: GalleryImage[];
}

export default function ImageGallery({ images }: ImageGalleryProps) {
  return (
    <div>
      <Typography.Text type="secondary" style={{ display: 'block', marginBottom: 12 }}>
        {images.length} image{images.length !== 1 ? 's' : ''}
      </Typography.Text>
      <Image.PreviewGroup>
        <Row gutter={[16, 16]}>
          {images.map((img, index) => (
            <Col span={6} key={index}>
              <div style={{ position: 'relative' }}>
                <Image
                  src={img.url}
                  alt={img.filename}
                  style={{ width: '100%', objectFit: 'cover', borderRadius: 4 }}
                />
                {img.label && (
                  <Tag
                    color="blue"
                    style={{ position: 'absolute', top: 8, left: 8, margin: 0 }}
                  >
                    {img.label}
                  </Tag>
                )}
              </div>
              <Typography.Text
                ellipsis
                type="secondary"
                style={{ display: 'block', marginTop: 4, fontSize: 12 }}
              >
                {img.filename}
              </Typography.Text>
            </Col>
          ))}
        </Row>
      </Image.PreviewGroup>
    </div>
  );
}
