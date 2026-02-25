import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { UserProvider } from './contexts/UserContext';
import { ConversationProvider } from './contexts/ConversationContext';
import { UserSelection } from './components/UserSelection';
import { MainLayout } from './components/MainLayout';
import { ChatInterface } from './components/ChatInterface';
import { DocumentsList } from './components/DocumentsList';

function App() {
  return (
    <BrowserRouter>
      <UserProvider>
        <ConversationProvider>
          <Routes>
            <Route path="/" element={<UserSelection />} />
            <Route path="/" element={<MainLayout />}>
              <Route path="chat" element={<ChatInterface />} />
              <Route path="documents" element={<DocumentsList />} />
            </Route>
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </ConversationProvider>
      </UserProvider>
    </BrowserRouter>
  );
}

export default App;
