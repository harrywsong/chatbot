import { useState, useRef, useEffect } from 'react';
import { Send } from 'lucide-react';
import { useUser } from '../contexts/UserContext';
import { useConversation } from '../contexts/ConversationContext';
import type { Message } from '../lib/api';
import { raspberryPiAPI } from '../lib/api';
import { generateUUID } from '../lib/uuid';
import { Input } from './ui/Input';
import { Button } from './ui/Button';

export function ChatInterface() {
  const { session } = useUser();
  const { currentConversation, messages, addMessage } = useConversation();
  const [input, setInput] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);
  const messagesEndRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    
    if (!input.trim() || !session || !currentConversation || isSubmitting) return;

    const userMessage: Message = {
      id: generateUUID(),
      conversation_id: currentConversation.id,
      role: 'user',
      content: input.trim(),
      timestamp: new Date().toISOString(),
      sources: null,
    };

    addMessage(userMessage);
    setInput('');
    setIsSubmitting(true);

    try {
      const queryRequest = {
        query: userMessage.content,
        user_id: session.user_id,
        conversation_id: currentConversation.id,
      };
      
      console.log('Submitting query request:', queryRequest);
      
      const response = await raspberryPiAPI.submitQuery(queryRequest);

      const assistantMessage: Message = {
        id: generateUUID(),
        conversation_id: currentConversation.id,
        role: 'assistant',
        content: response.response.answer,
        timestamp: response.timestamp,
        sources: response.response.sources.map(s => s.id),
      };

      addMessage(assistantMessage);
    } catch (error) {
      console.error('Failed to submit query:', error);
      
      const errorMessage: Message = {
        id: generateUUID(),
        conversation_id: currentConversation.id,
        role: 'assistant',
        content: 'Sorry, I encountered an error processing your request. Please try again.',
        timestamp: new Date().toISOString(),
        sources: null,
      };
      
      addMessage(errorMessage);
    } finally {
      setIsSubmitting(false);
    }
  };

  const formatTimestamp = (timestamp: string) => {
    const date = new Date(timestamp);
    return date.toLocaleTimeString('en-US', { 
      hour: '2-digit', 
      minute: '2-digit',
      hour12: true 
    });
  };

  if (!currentConversation) {
    return (
      <div className="flex-1 flex items-center justify-center">
        <div className="text-center px-6">
          <h2 
            className="text-3xl md:text-4xl mb-4"
            style={{ 
              letterSpacing: 'var(--letter-spacing-tight)',
              color: 'var(--color-foreground)'
            }}
          >
            No conversation selected
          </h2>
          <p style={{ color: 'var(--color-muted-foreground)' }}>
            Create a new conversation or select an existing one
          </p>
        </div>
      </div>
    );
  }

  return (
    <div className="flex-1 flex flex-col h-screen">
      {/* Messages */}
      <div 
        className="flex-1 overflow-y-auto px-6 py-8"
        role="log"
        aria-live="polite"
        aria-label="Chat messages"
      >
        <div className="max-w-3xl mx-auto space-y-8">
          {messages.map((message, index) => (
            <div
              key={message.id}
              className="animate-fade-in"
              style={{
                animationDelay: `${index * 80}ms`,
                animationFillMode: 'backwards'
              }}
            >
              <div className="mb-2 flex items-center gap-3">
                <span
                  className="text-xs uppercase font-semibold"
                  style={{
                    color: message.role === 'user' ? 'var(--color-accent)' : 'var(--color-foreground)',
                    fontFamily: 'var(--font-mono)',
                    letterSpacing: 'var(--letter-spacing-wider)',
                  }}
                >
                  {message.role === 'user' ? 'You' : 'Assistant'}
                </span>
                <span
                  className="text-xs uppercase"
                  style={{
                    color: 'var(--color-muted-foreground)',
                    fontFamily: 'var(--font-mono)',
                    letterSpacing: 'var(--letter-spacing-wide)',
                  }}
                >
                  {formatTimestamp(message.timestamp)}
                </span>
              </div>
              
              <div
                className="text-base leading-relaxed whitespace-pre-wrap"
                style={{ color: 'var(--color-foreground)' }}
              >
                {message.content}
              </div>

              {message.sources && message.sources.length > 0 && (
                <div className="mt-3">
                  <span
                    className="text-sm underline"
                    style={{ 
                      color: 'var(--color-accent)',
                      textDecorationThickness: '1px',
                      textUnderlineOffset: '3px'
                    }}
                  >
                    {message.sources.length} source{message.sources.length > 1 ? 's' : ''} cited
                  </span>
                </div>
              )}
            </div>
          ))}

          {isSubmitting && (
            <div className="flex items-center gap-2">
              <span
                className="text-xs uppercase font-semibold"
                style={{
                  color: 'var(--color-foreground)',
                  fontFamily: 'var(--font-mono)',
                  letterSpacing: 'var(--letter-spacing-wider)',
                }}
              >
                Assistant
              </span>
              <div className="flex gap-1">
                <span className="animate-pulse" style={{ color: 'var(--color-accent)' }}>•</span>
                <span className="animate-pulse" style={{ color: 'var(--color-accent)', animationDelay: '150ms' }}>•</span>
                <span className="animate-pulse" style={{ color: 'var(--color-accent)', animationDelay: '300ms' }}>•</span>
              </div>
            </div>
          )}

          <div ref={messagesEndRef} />
        </div>
      </div>

      {/* Input */}
      <div 
        className="border-t px-6 py-6"
        style={{ borderColor: 'var(--color-border)' }}
      >
        <form onSubmit={handleSubmit} className="max-w-3xl mx-auto">
          <div className="flex gap-3">
            <Input
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="Ask about your documents..."
              disabled={isSubmitting}
              className="flex-1"
              aria-label="Message input"
            />
            <Button
              type="submit"
              variant="primary"
              disabled={!input.trim() || isSubmitting}
              aria-label="Send message"
            >
              <Send size={18} strokeWidth={1.5} />
            </Button>
          </div>
        </form>
      </div>
    </div>
  );
}
