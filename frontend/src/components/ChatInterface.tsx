import { useState, useRef, useEffect } from 'react';
import { Send } from 'lucide-react';
import { useUser } from '../contexts/UserContext';
import { useConversation } from '../contexts/ConversationContext';
import type { Message } from '../lib/api';
import { raspberryPiAPI, ollamaAPI, type OllamaMessage } from '../lib/api';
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
      // Step 1: Retrieve context from Pi (RAG retrieval)
      console.log('Retrieving context from Pi...');
      const retrieveResponse = await raspberryPiAPI.retrieveContext({
        query: userMessage.content,
        user_id: session.user_id,
        top_k: 20, // Increased for better coverage of multiple documents
      });

      // Group chunks by document to avoid duplicates
      const documentMap = new Map<string, {
        filename: string;
        chunks: typeof retrieveResponse.chunks;
      }>();

      retrieveResponse.chunks.forEach(chunk => {
        const docId = chunk.document_id;
        if (!documentMap.has(docId)) {
          documentMap.set(docId, {
            filename: chunk.document_filename || 'Unknown',
            chunks: []
          });
        }
        documentMap.get(docId)!.chunks.push(chunk);
      });

      console.log(`Retrieved ${documentMap.size} unique documents with ${retrieveResponse.chunks.length} total chunks`);
      console.log('Document filenames:', Array.from(documentMap.values()).map(d => d.filename));

      // Limit to top documents by average similarity score to avoid overwhelming the LLM
      const documentsWithScores = Array.from(documentMap.entries()).map(([docId, doc]) => {
        const avgScore = doc.chunks.reduce((sum, c) => sum + c.similarity_score, 0) / doc.chunks.length;
        return { docId, doc, avgScore };
      });

      // Sort by average similarity and take top 4 documents (reduced to avoid overwhelming small models)
      const topDocuments = documentsWithScores
        .sort((a, b) => b.avgScore - a.avgScore)
        .slice(0, 4);

      console.log(`Using top ${topDocuments.length} documents by relevance`);

      // Build context with top documents
      const contextText = topDocuments
        .map(({ doc }, idx) => {
          const combinedText = doc.chunks
            .sort((a, b) => a.chunk_index - b.chunk_index)
            .map(c => c.text_content)
            .join('\n');
          return `[Document ${idx + 1}: ${doc.filename}]\n${combinedText}`;
        })
        .join('\n\n---\n\n');

      // Get conversation history for context
      const conversationHistory: OllamaMessage[] = messages
        .slice(-6) // Last 3 exchanges (6 messages)
        .map(msg => ({
          role: msg.role as 'user' | 'assistant',
          content: msg.content,
        }));

      // Detect query language (simple heuristic)
      const hasKorean = /[\u3131-\uD79D]/.test(userMessage.content);
      const queryLanguage = hasKorean ? 'Korean' : 'English';

      // Get current date for context
      const currentDate = new Date();
      const currentYear = currentDate.getFullYear();
      const currentMonth = currentDate.toLocaleString('en-US', { month: 'long' });

      // Build Ollama messages with system prompt
      const ollamaMessages: OllamaMessage[] = [
        {
          role: 'system',
          content: `You are a helpful assistant that answers questions based on the documents provided below. Answer in ${queryLanguage}.

Current date: ${currentMonth} ${currentDate.getDate()}, ${currentYear}

Important: When you see 2-digit years in dates (like "22", "23", "24", "25", "26"), interpret them as 20XX (2022-2026), not 19XX. For example, "26/02/22" means February 26, 2022 or February 22, 2026 depending on the date format (DD/MM/YY or MM/DD/YY). Given the current year is ${currentYear}, recent receipts are likely from ${currentYear - 1} or ${currentYear}.

Documents:
${contextText}`,
        },
        ...conversationHistory,
        {
          role: 'user',
          content: userMessage.content,
        },
      ];

      // Step 2: Generate response using local Ollama
      console.log('Generating response with local Ollama...');
      const answer = await ollamaAPI.generate(ollamaMessages);

      // Check for empty response
      if (!answer || answer.trim().length === 0) {
        throw new Error('LLM returned empty response. Try asking a simpler question or check if Ollama is working properly.');
      }

      // Extract unique source document IDs
      const sourceIds = [...new Set(retrieveResponse.chunks.map(c => c.document_id))];

      const assistantMessage: Message = {
        id: generateUUID(),
        conversation_id: currentConversation.id,
        role: 'assistant',
        content: answer,
        timestamp: new Date().toISOString(),
        sources: sourceIds.length > 0 ? sourceIds : null,
        sourceFilenames: topDocuments.map(d => d.doc.filename), // Store filenames for display
      };

      addMessage(assistantMessage);

      // Step 3: Save messages to Pi backend
      console.log('Saving conversation to Pi...');
      await raspberryPiAPI.saveMessage(
        currentConversation.id,
        session.user_id,
        'user',
        userMessage.content
      );
      await raspberryPiAPI.saveMessage(
        currentConversation.id,
        session.user_id,
        'assistant',
        answer,
        sourceIds
      );

    } catch (error) {
      console.error('Failed to process query:', error);
      
      let errorContent = 'Sorry, I encountered an error processing your request.';
      if (error instanceof Error) {
        if (error.message.includes('Ollama')) {
          errorContent += ' Make sure Ollama is running locally on your machine.';
        } else {
          errorContent += ' Please try again.';
        }
      }
      
      const errorMessage: Message = {
        id: generateUUID(),
        conversation_id: currentConversation.id,
        role: 'assistant',
        content: errorContent,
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
                animationFillMode: 'backwards',
                marginLeft: message.role === 'assistant' ? '0' : '2rem',
                marginRight: message.role === 'user' ? '0' : '2rem',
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
                className="text-base leading-relaxed whitespace-pre-wrap p-4 rounded-lg"
                style={{ 
                  color: 'var(--color-foreground)',
                  backgroundColor: message.role === 'user' 
                    ? 'rgba(var(--color-accent-rgb, 59, 130, 246), 0.05)'
                    : 'rgba(128, 128, 128, 0.05)',
                  border: message.role === 'user'
                    ? '1px solid rgba(var(--color-accent-rgb, 59, 130, 246), 0.1)'
                    : '1px solid rgba(128, 128, 128, 0.1)',
                }}
              >
                {message.content}
              </div>

              {message.sources && message.sources.length > 0 && (
                <div className="mt-3">
                  <span
                    className="text-sm underline cursor-help"
                    style={{ 
                      color: 'var(--color-accent)',
                      textDecorationThickness: '1px',
                      textUnderlineOffset: '3px'
                    }}
                    title={message.sourceFilenames?.join('\n') || message.sources.join('\n')}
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
