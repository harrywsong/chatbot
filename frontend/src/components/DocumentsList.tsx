import { useEffect, useState } from 'react';
import { FileText, Loader2, ChevronDown, ChevronRight, Folder } from 'lucide-react';
import { useUser } from '../contexts/UserContext';
import { raspberryPiAPI, type Document } from '../lib/api';

interface DocumentGroup {
  date: string;
  displayDate: string;
  documents: Document[];
}

export function DocumentsList() {
  const { session } = useUser();
  const [documents, setDocuments] = useState<Document[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [expandedGroups, setExpandedGroups] = useState<Set<string>>(new Set());

  useEffect(() => {
    console.log('[DocumentsList] Component mounted, session:', session);
    
    if (!session) {
      console.log('[DocumentsList] No session, skipping fetch');
      setDocuments([]);
      setIsLoading(false);
      return;
    }

    const fetchDocuments = async () => {
      console.log('[DocumentsList] Fetching documents for user:', session.user_id);
      setIsLoading(true);
      setError(null);
      try {
        const docs = await raspberryPiAPI.getDocuments(session.user_id);
        console.log('[DocumentsList] Fetched documents:', docs);
        setDocuments(docs);
      } catch (err) {
        console.error('[DocumentsList] Failed to fetch documents:', err);
        setError(`Failed to load documents: ${err}`);
      } finally {
        setIsLoading(false);
      }
    };

    fetchDocuments();
  }, [session]);

  // Group documents by processing date
  const groupedDocuments: DocumentGroup[] = documents.reduce((groups: DocumentGroup[], doc) => {
    const date = new Date(doc.upload_timestamp);
    const dateKey = date.toLocaleDateString('en-US', { timeZone: 'America/Toronto' }); // MM/DD/YYYY in Toronto time
    const displayDate = date.toLocaleString('en-US', {
      timeZone: 'America/Toronto',
      weekday: 'long',
      year: 'numeric',
      month: 'long',
      day: 'numeric',
      hour: 'numeric',
      minute: '2-digit',
      hour12: true
    });

    const existingGroup = groups.find(g => g.date === dateKey);
    if (existingGroup) {
      existingGroup.documents.push(doc);
    } else {
      groups.push({
        date: dateKey,
        displayDate,
        documents: [doc]
      });
    }
    return groups;
  }, []).sort((a, b) => b.date.localeCompare(a.date)); // Sort by date descending

  const toggleGroup = (dateKey: string) => {
    setExpandedGroups(prev => {
      const newSet = new Set(prev);
      if (newSet.has(dateKey)) {
        newSet.delete(dateKey);
      } else {
        newSet.add(dateKey);
      }
      return newSet;
    });
  };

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

        {groupedDocuments.length === 0 ? (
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
          <div className="space-y-3">
            {groupedDocuments.map((group) => {
              const isExpanded = expandedGroups.has(group.date);
              return (
                <div key={group.date}>
                  {/* Group Header */}
                  <button
                    onClick={() => toggleGroup(group.date)}
                    className="w-full border rounded-lg p-4 flex items-center gap-3 transition-colors"
                    style={{
                      borderColor: 'var(--color-border)',
                      backgroundColor: 'var(--color-card)',
                    }}
                    onMouseEnter={(e) => {
                      e.currentTarget.style.backgroundColor = 'var(--color-accent-muted)';
                    }}
                    onMouseLeave={(e) => {
                      e.currentTarget.style.backgroundColor = 'var(--color-card)';
                    }}
                  >
                    {isExpanded ? (
                      <ChevronDown size={20} strokeWidth={1.5} style={{ color: 'var(--color-accent)' }} />
                    ) : (
                      <ChevronRight size={20} strokeWidth={1.5} style={{ color: 'var(--color-muted-foreground)' }} />
                    )}
                    <Folder 
                      size={20} 
                      strokeWidth={1.5}
                      style={{ color: 'var(--color-accent)' }}
                    />
                    <div className="flex-1 text-left">
                      <p 
                        className="text-base font-semibold"
                        style={{ color: 'var(--color-foreground)' }}
                      >
                        {group.displayDate}
                      </p>
                      <p 
                        className="text-sm"
                        style={{ color: 'var(--color-muted-foreground)' }}
                      >
                        {group.documents.length} {group.documents.length === 1 ? 'document' : 'documents'}
                      </p>
                    </div>
                  </button>

                  {/* Expanded Documents */}
                  {isExpanded && (
                    <div className="ml-8 mt-2 space-y-2">
                      {group.documents.map((doc) => (
                        <div
                          key={doc.id}
                          className="border rounded-lg p-4 flex items-start gap-3"
                          style={{
                            borderColor: 'var(--color-border)',
                            backgroundColor: 'var(--color-card)',
                          }}
                        >
                          <FileText 
                            size={20} 
                            strokeWidth={1.5}
                            style={{ color: 'var(--color-accent)' }}
                          />
                          <div className="flex-1">
                            <h3 
                              className="text-base font-semibold mb-1"
                              style={{ color: 'var(--color-foreground)' }}
                            >
                              {doc.filename}
                            </h3>
                            <p 
                              className="text-sm"
                              style={{ color: 'var(--color-muted-foreground)' }}
                            >
                              {doc.file_type.toUpperCase()}
                              {doc.detected_languages.length > 0 && ` • ${doc.detected_languages.join(', ')}`}
                            </p>
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
}
