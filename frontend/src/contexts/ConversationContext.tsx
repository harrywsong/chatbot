import { createContext, useContext, useState, useEffect } from 'react';
import type { ReactNode } from 'react';
import type { Conversation, ConversationSummary, Message } from '../lib/api';
import { raspberryPiAPI } from '../lib/api';
import { useUser } from './UserContext';

interface ConversationContextType {
  conversations: ConversationSummary[];
  currentConversation: Conversation | null;
  messages: Message[];
  isLoading: boolean;
  createConversation: () => Promise<void>;
  selectConversation: (conversationId: string) => Promise<void>;
  deleteConversation: (conversationId: string) => Promise<void>;
  refreshConversations: () => Promise<void>;
  addMessage: (message: Message) => void;
}

const ConversationContext = createContext<ConversationContextType | undefined>(undefined);

export function ConversationProvider({ children }: { children: ReactNode }) {
  const { session } = useUser();
  const [conversations, setConversations] = useState<ConversationSummary[]>([]);
  const [currentConversation, setCurrentConversation] = useState<Conversation | null>(null);
  const [messages, setMessages] = useState<Message[]>([]);
  const [isLoading, setIsLoading] = useState(false);

  // Load conversations when user session changes
  useEffect(() => {
    if (session) {
      refreshConversations();
    } else {
      setConversations([]);
      setCurrentConversation(null);
      setMessages([]);
    }
  }, [session]);

  const refreshConversations = async () => {
    if (!session) return;
    
    setIsLoading(true);
    try {
      const convs = await raspberryPiAPI.getConversations(session.user_id);
      setConversations(convs);
    } finally {
      setIsLoading(false);
    }
  };

  const createConversation = async () => {
    if (!session) return;
    
    setIsLoading(true);
    try {
      const newConv = await raspberryPiAPI.createConversation(session.user_id);
      await refreshConversations();
      setCurrentConversation(newConv);
      setMessages([]);
    } finally {
      setIsLoading(false);
    }
  };

  const selectConversation = async (conversationId: string) => {
    if (!session) return;
    
    setIsLoading(true);
    try {
      const history = await raspberryPiAPI.getConversationHistory(conversationId, session.user_id);
      const conv = conversations.find(c => c.id === conversationId);
      if (conv) {
        setCurrentConversation(conv);
        setMessages(history);
      }
    } finally {
      setIsLoading(false);
    }
  };

  const deleteConversation = async (conversationId: string) => {
    if (!session) return;
    
    setIsLoading(true);
    try {
      await raspberryPiAPI.deleteConversation(conversationId, session.user_id);
      await refreshConversations();
      
      // If we deleted the current conversation, clear it
      if (currentConversation?.id === conversationId) {
        setCurrentConversation(null);
        setMessages([]);
      }
    } finally {
      setIsLoading(false);
    }
  };

  const addMessage = (message: Message) => {
    setMessages(prev => [...prev, message]);
  };

  return (
    <ConversationContext.Provider
      value={{
        conversations,
        currentConversation,
        messages,
        isLoading,
        createConversation,
        selectConversation,
        deleteConversation,
        refreshConversations,
        addMessage,
      }}
    >
      {children}
    </ConversationContext.Provider>
  );
}

export function useConversation() {
  const context = useContext(ConversationContext);
  if (context === undefined) {
    throw new Error('useConversation must be used within a ConversationProvider');
  }
  return context;
}
