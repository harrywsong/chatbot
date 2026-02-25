import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Menu, X, Plus, Trash2 } from 'lucide-react';
import { useUser } from '../contexts/UserContext';
import { useConversation } from '../contexts/ConversationContext';
import { Button } from './ui/Button';

const USER_NAMES: Record<number, string> = {
  1: 'Harry',
  2: 'Ryan',
  3: 'Mom',
};

export function ConversationSidebar() {
  const { session, logout } = useUser();
  const { conversations, currentConversation, createConversation, selectConversation, deleteConversation } = useConversation();
  const navigate = useNavigate();
  const [isOpen, setIsOpen] = useState(false);

  const handleLogout = async () => {
    await logout();
    navigate('/');
  };

  const handleNewConversation = async () => {
    await createConversation();
    setIsOpen(false);
  };

  const handleSelectConversation = async (conversationId: string) => {
    await selectConversation(conversationId);
    setIsOpen(false);
  };

  const handleDeleteConversation = async (e: React.MouseEvent, conversationId: string) => {
    e.stopPropagation();
    if (confirm('Delete this conversation?')) {
      await deleteConversation(conversationId);
    }
  };

  const formatTimestamp = (timestamp: string) => {
    const date = new Date(timestamp);
    const now = new Date();
    const diffMs = now.getTime() - date.getTime();
    const diffMins = Math.floor(diffMs / 60000);
    const diffHours = Math.floor(diffMs / 3600000);
    const diffDays = Math.floor(diffMs / 86400000);

    if (diffMins < 1) return 'Just now';
    if (diffMins < 60) return `${diffMins}m ago`;
    if (diffHours < 24) return `${diffHours}h ago`;
    if (diffDays < 7) return `${diffDays}d ago`;
    return date.toLocaleDateString();
  };

  const sidebarContent = (
    <div className="h-full flex flex-col" style={{ backgroundColor: 'var(--color-background)' }}>
      {/* Header */}
      <div className="p-6 border-b" style={{ borderColor: 'var(--color-border)' }}>
        <div className="flex items-center justify-between mb-4">
          <h2 className="text-xl font-semibold" style={{ color: 'var(--color-foreground)' }}>
            {session && USER_NAMES[session.user_id]}
          </h2>
          <button
            onClick={handleLogout}
            className="text-sm transition-colors duration-150"
            style={{ color: 'var(--color-muted-foreground)' }}
            onMouseEnter={(e) => e.currentTarget.style.color = 'var(--color-accent)'}
            onMouseLeave={(e) => e.currentTarget.style.color = 'var(--color-muted-foreground)'}
          >
            Logout
          </button>
        </div>
        
        <Button
          onClick={handleNewConversation}
          variant="primary"
          className="w-full"
        >
          <Plus size={18} strokeWidth={1.5} />
          New Conversation
        </Button>
      </div>

      {/* Conversation List */}
      <div className="flex-1 overflow-y-auto">
        {conversations.length === 0 ? (
          <div className="p-6 text-center" style={{ color: 'var(--color-muted-foreground)' }}>
            <p className="text-sm">No conversations yet</p>
          </div>
        ) : (
          <div className="py-2">
            {conversations.map((conv) => (
              <button
                key={conv.id}
                onClick={() => handleSelectConversation(conv.id)}
                className="w-full text-left px-6 py-4 transition-colors duration-150 relative group"
                style={{
                  backgroundColor: currentConversation?.id === conv.id ? 'var(--color-card)' : 'transparent',
                  borderLeft: currentConversation?.id === conv.id ? '2px solid var(--color-accent)' : '2px solid transparent',
                }}
                onMouseEnter={(e) => {
                  if (currentConversation?.id !== conv.id) {
                    e.currentTarget.style.backgroundColor = 'var(--color-card)';
                  }
                }}
                onMouseLeave={(e) => {
                  if (currentConversation?.id !== conv.id) {
                    e.currentTarget.style.backgroundColor = 'transparent';
                  }
                }}
              >
                <div className="flex items-start justify-between gap-2">
                  <div className="flex-1 min-w-0">
                    <p 
                      className="text-sm font-medium mb-1 truncate"
                      style={{ color: 'var(--color-foreground)' }}
                    >
                      {conv.title || conv.first_message_preview || 'New conversation'}
                    </p>
                    <p 
                      className="text-xs uppercase"
                      style={{ 
                        color: 'var(--color-muted-foreground)',
                        fontFamily: 'var(--font-mono)',
                        letterSpacing: 'var(--letter-spacing-wide)'
                      }}
                    >
                      {formatTimestamp(conv.updated_at)}
                    </p>
                  </div>
                  
                  <button
                    onClick={(e) => handleDeleteConversation(e, conv.id)}
                    className="opacity-0 group-hover:opacity-100 transition-opacity p-1"
                    style={{ color: 'var(--color-muted-foreground)' }}
                    onMouseEnter={(e) => e.currentTarget.style.color = 'var(--color-accent)'}
                    onMouseLeave={(e) => e.currentTarget.style.color = 'var(--color-muted-foreground)'}
                    aria-label="Delete conversation"
                  >
                    <Trash2 size={16} strokeWidth={1.5} />
                  </button>
                </div>
              </button>
            ))}
          </div>
        )}
      </div>
    </div>
  );

  return (
    <>
      {/* Mobile Menu Button */}
      <button
        onClick={() => setIsOpen(!isOpen)}
        className="lg:hidden fixed top-4 left-4 z-50 p-2"
        style={{ 
          backgroundColor: 'var(--color-card)',
          color: 'var(--color-foreground)',
          border: '1px solid var(--color-border)'
        }}
        aria-label="Toggle menu"
      >
        {isOpen ? <X size={24} strokeWidth={1.5} /> : <Menu size={24} strokeWidth={1.5} />}
      </button>

      {/* Mobile Drawer Overlay */}
      {isOpen && (
        <div
          className="lg:hidden fixed inset-0 bg-black/50 z-40"
          onClick={() => setIsOpen(false)}
        />
      )}

      {/* Sidebar */}
      <aside
        className={`
          fixed lg:static inset-y-0 left-0 z-40
          w-[280px] border-r
          transform transition-transform duration-200
          ${isOpen ? 'translate-x-0' : '-translate-x-full lg:translate-x-0'}
        `}
        style={{ borderColor: 'var(--color-border)' }}
      >
        {sidebarContent}
      </aside>
    </>
  );
}
