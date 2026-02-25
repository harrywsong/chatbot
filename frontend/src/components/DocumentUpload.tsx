import { useState, useRef } from 'react';
import { Upload, File, CheckCircle, XCircle } from 'lucide-react';
import { useUser } from '../contexts/UserContext';
import { processingServerAPI } from '../lib/api';
import { Button } from './ui/Button';

interface UploadStatus {
  file: File;
  status: 'uploading' | 'success' | 'error';
  message?: string;
  documentId?: string;
}

export function DocumentUpload() {
  const { session } = useUser();
  const [uploads, setUploads] = useState<UploadStatus[]>([]);
  const [isDragging, setIsDragging] = useState(false);
  const fileInputRef = useRef<HTMLInputElement>(null);

  const handleFiles = async (files: FileList | null) => {
    if (!files || !session) return;

    const fileArray = Array.from(files);
    const newUploads: UploadStatus[] = fileArray.map(file => ({
      file,
      status: 'uploading' as const,
    }));

    setUploads(prev => [...newUploads, ...prev]);

    for (let i = 0; i < fileArray.length; i++) {
      const file = fileArray[i];
      try {
        const result = await processingServerAPI.uploadDocument(file, session.user_id);
        
        setUploads(prev => prev.map(upload => 
          upload.file === file
            ? { ...upload, status: 'success', documentId: result.document_id, message: 'Upload successful' }
            : upload
        ));
      } catch (error) {
        setUploads(prev => prev.map(upload =>
          upload.file === file
            ? { ...upload, status: 'error', message: error instanceof Error ? error.message : 'Upload failed' }
            : upload
        ));
      }
    }
  };

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    setIsDragging(false);
    handleFiles(e.dataTransfer.files);
  };

  const handleDragOver = (e: React.DragEvent) => {
    e.preventDefault();
    setIsDragging(true);
  };

  const handleDragLeave = () => {
    setIsDragging(false);
  };

  const handleFileSelect = (e: React.ChangeEvent<HTMLInputElement>) => {
    handleFiles(e.target.files);
  };

  const formatFileSize = (bytes: number) => {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  };

  return (
    <div className="flex-1 overflow-y-auto px-6 py-8">
      <div className="max-w-4xl mx-auto">
        <h1
          className="text-4xl md:text-5xl mb-4"
          style={{
            letterSpacing: 'var(--letter-spacing-tighter)',
            color: 'var(--color-foreground)'
          }}
        >
          Upload Documents
        </h1>
        <p className="text-lg mb-12" style={{ color: 'var(--color-muted-foreground)' }}>
          Upload PDFs, images, or text files to add to your knowledge base
        </p>

        {/* Drop Zone */}
        <div
          onDrop={handleDrop}
          onDragOver={handleDragOver}
          onDragLeave={handleDragLeave}
          className="border-2 border-dashed p-12 text-center transition-colors duration-150 mb-8"
          style={{
            borderColor: isDragging ? 'var(--color-accent)' : 'var(--color-border)',
            backgroundColor: isDragging ? 'var(--color-card)' : 'transparent',
          }}
        >
          <Upload
            size={48}
            strokeWidth={1.5}
            className="mx-auto mb-4"
            style={{ color: 'var(--color-muted-foreground)' }}
          />
          <p className="text-lg mb-4" style={{ color: 'var(--color-foreground)' }}>
            Drag and drop files here
          </p>
          <p className="text-sm mb-6" style={{ color: 'var(--color-muted-foreground)' }}>
            or
          </p>
          <Button
            onClick={() => fileInputRef.current?.click()}
            variant="primary"
          >
            Select Files
          </Button>
          <input
            ref={fileInputRef}
            type="file"
            multiple
            accept=".pdf,.txt,.png,.jpg,.jpeg"
            onChange={handleFileSelect}
            className="hidden"
          />
        </div>

        {/* Upload List */}
        {uploads.length > 0 && (
          <div>
            <h2
              className="text-2xl mb-6"
              style={{
                letterSpacing: 'var(--letter-spacing-tight)',
                color: 'var(--color-foreground)'
              }}
            >
              Recent Uploads
            </h2>
            <div className="space-y-4">
              {uploads.map((upload, index) => (
                <div
                  key={index}
                  className="border p-6 flex items-start gap-4"
                  style={{ borderColor: 'var(--color-border)' }}
                >
                  <div className="flex-shrink-0">
                    {upload.status === 'uploading' && (
                      <div className="animate-pulse">
                        <File size={24} strokeWidth={1.5} style={{ color: 'var(--color-muted-foreground)' }} />
                      </div>
                    )}
                    {upload.status === 'success' && (
                      <CheckCircle size={24} strokeWidth={1.5} style={{ color: 'var(--color-accent)' }} />
                    )}
                    {upload.status === 'error' && (
                      <XCircle size={24} strokeWidth={1.5} style={{ color: 'var(--color-accent)' }} />
                    )}
                  </div>

                  <div className="flex-1 min-w-0">
                    <p
                      className="font-medium mb-1 truncate"
                      style={{ color: 'var(--color-foreground)' }}
                    >
                      {upload.file.name}
                    </p>
                    <p
                      className="text-xs uppercase mb-2"
                      style={{
                        color: 'var(--color-muted-foreground)',
                        fontFamily: 'var(--font-mono)',
                        letterSpacing: 'var(--letter-spacing-wide)'
                      }}
                    >
                      {formatFileSize(upload.file.size)} • {upload.file.type || 'Unknown type'}
                    </p>
                    {upload.message && (
                      <p
                        className="text-sm"
                        style={{
                          color: upload.status === 'error' ? 'var(--color-accent)' : 'var(--color-muted-foreground)'
                        }}
                      >
                        {upload.message}
                      </p>
                    )}
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
