import { useNavigate } from 'react-router-dom';
import { useUser } from '../contexts/UserContext';

const USERS = [
  { id: 1, name: 'Harry', username: 'harry' },
  { id: 2, name: 'Ryan', username: 'ryan' },
  { id: 3, name: 'Mom', username: 'mom' },
];

export function UserSelection() {
  const { selectUser, isLoading } = useUser();
  const navigate = useNavigate();

  const handleUserSelect = async (userId: number) => {
    try {
      await selectUser(userId);
      navigate('/chat');
    } catch (error) {
      console.error('Failed to select user:', error);
    }
  };

  return (
    <div className="min-h-screen flex items-center justify-center" style={{ backgroundColor: 'var(--color-background)' }}>
      <div className="text-center px-6">
        <h1 
          className="text-4xl md:text-5xl lg:text-6xl mb-16"
          style={{ 
            letterSpacing: 'var(--letter-spacing-tighter)',
            color: 'var(--color-foreground)'
          }}
        >
          Who's using the chatbot?
        </h1>
        
        <div className="flex flex-col gap-6 max-w-md mx-auto">
          {USERS.map((user) => (
            <button
              key={user.id}
              onClick={() => handleUserSelect(user.id)}
              disabled={isLoading}
              className="h-20 text-2xl font-semibold transition-all duration-150"
              style={{
                backgroundColor: 'transparent',
                border: '1px solid var(--color-border)',
                color: 'var(--color-foreground)',
                letterSpacing: 'var(--letter-spacing-wide)',
                textTransform: 'uppercase',
              }}
              onMouseEnter={(e) => {
                e.currentTarget.style.borderColor = 'var(--color-accent)';
                e.currentTarget.style.transform = 'scale(1.02)';
              }}
              onMouseLeave={(e) => {
                e.currentTarget.style.borderColor = 'var(--color-border)';
                e.currentTarget.style.transform = 'scale(1)';
              }}
              aria-label={`Select ${user.name}`}
            >
              {user.name}
            </button>
          ))}
        </div>
      </div>
    </div>
  );
}
