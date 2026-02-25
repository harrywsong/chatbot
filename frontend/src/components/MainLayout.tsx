import { Outlet, Link, useLocation } from 'react-router-dom';
import { MessageSquare, FileText } from 'lucide-react';
import { ConversationSidebar } from './ConversationSidebar';

export function MainLayout() {
  const location = useLocation();

  return (
    <div className="flex h-screen" style={{ backgroundColor: 'var(--color-background)' }}>
      <ConversationSidebar />
      
      <div className="flex-1 flex flex-col">
        {/* Top Navigation */}
        <nav 
          className="border-b px-6 py-4 flex gap-6"
          style={{ borderColor: 'var(--color-border)' }}
        >
          <Link
            to="/chat"
            className="flex items-center gap-2 text-sm font-semibold uppercase transition-colors duration-150"
            style={{
              color: location.pathname === '/chat' ? 'var(--color-accent)' : 'var(--color-muted-foreground)',
              letterSpacing: 'var(--letter-spacing-wide)',
            }}
            onMouseEnter={(e) => {
              if (location.pathname !== '/chat') {
                e.currentTarget.style.color = 'var(--color-foreground)';
              }
            }}
            onMouseLeave={(e) => {
              if (location.pathname !== '/chat') {
                e.currentTarget.style.color = 'var(--color-muted-foreground)';
              }
            }}
          >
            <MessageSquare size={18} strokeWidth={1.5} />
            Chat
          </Link>
          
          <Link
            to="/documents"
            className="flex items-center gap-2 text-sm font-semibold uppercase transition-colors duration-150"
            style={{
              color: location.pathname === '/documents' ? 'var(--color-accent)' : 'var(--color-muted-foreground)',
              letterSpacing: 'var(--letter-spacing-wide)',
            }}
            onMouseEnter={(e) => {
              if (location.pathname !== '/documents') {
                e.currentTarget.style.color = 'var(--color-foreground)';
              }
            }}
            onMouseLeave={(e) => {
              if (location.pathname !== '/documents') {
                e.currentTarget.style.color = 'var(--color-muted-foreground)';
              }
            }}
          >
            <FileText size={18} strokeWidth={1.5} />
            Documents
          </Link>
        </nav>

        <Outlet />
      </div>
    </div>
  );
}
