import { useEffect, useState } from 'react';
import { FileText, Loader2 } from 'lucide-react';
import { useUser } from '../contexts/UserContext';
import { raspberryPiAPI, type Document } from '../lib/api';

export function DocumentsList() {
  const { session } = useUser();
  const [documents, setDocuments] = useState<Document[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!session) {
      setDocuments([]);
      setIsLoading(false);
      return;
    }

    const fetchDocuments = async () => {
      setIsLoading(true);
      setError(null);
      try {
        const docs = await raspberryPiAPI.getDocuments(session.user_id);
        setDocuments(docs);
      } catch (err) {
        console.error('Failed to fetch documents:', err);
        setError('Failed to load documents');
      } finally {
        setIsLoading(false);
      }
    };

    fetchDocuments();
  }, [session]);

  if (isLoading) {
    return (
      <div className="flex items-center justify-center h-full">
        <Loader2 className="animate-spin" size={32} style={{ color: 'var(--color-accent)' }} />
      </div>
    );
  }

  if (error) {
    return (
      <div className="flex items-center justify-center h-full">
        <div className="text-center">
          <p style={{ color: 'var(--color-destructive)' }}>{error}</p>
        </div>
      </div>
    );
  }

  return (
    <div className="flex-1 overflow-y-auto p-8">
      <div className="container-main">
        <h1 
          className="text-4xl font-bold mb-2"
          style={{ 
            letterSpacing: 'var(--letter-spacing-tight)',
            color: 'var(--color-foreground)'
          }}
        >
          Your Documents
        </h1>
        <p 
          className="text-base mb-8"
          style={{ 
            color: 'var(--color-muted-foreground)',
            lineHeight: 'var(--line-height-normal)'
          }}
        >
          Documents available for your chatbot context
        </p>

        {documents.length === 0 ? (
          <div 
            className="border rounded-lg p-12 text-center"
            style={{ 
              borderColor: 'var(--color-border)',
              backgroundColor: 'var(--color-card)'
            }}
          >
            <FileText 
              size={48} 
              strokeWidth={1.5}
              className="mx-auto mb-4"
              style={{ color: 'var(--color-muted-foreground)' }}
            />
            <p 
              className="text-lg font-medium mb-2"
              style={{ color: 'var(--color-foreground)' }}
            >
              No documents yet
            </p>
            <p 
              className="text-sm"
              style={{ color: 'var(--color-muted-foreground)' }}
            >
              Documents will appear here once they're uploaded by an administrator
            </p>
          </div>
        ) : (
          <div className="grid gap-4">
            {documents.map((doc) => (
              <div
                key={doc.id}
                className="border rounded-lg p-6 flex items-start gap-4"
                style={{
                  borderColor: 'var(--color-border)',
                  backgroundColor: 'var(--color-card)',
                }}
              >
                <FileText 
                  size={24} 
                  strokeWidth={1.5}
                  style={{ color: 'var(--color-accent)' }}
                />
                <div className="flex-1">
                  <h3 
                    className="text-lg font-semibold mb-1"
                    style={{ color: 'var(--color-foreground)' }}
                  >
                    {doc.filename}
                  </h3>
                  <p 
                    className="text-sm"
                    style={{ color: 'var(--color-muted-foreground)' }}
                  >
                    {doc.file_type.toUpperCase()} • Uploaded {new Date(doc.upload_timestamp).toLocaleDateString()}
                    {doc.detected_languages.length > 0 && ` • ${doc.detected_languages.join(', ')}`}
                  </p>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
