# Raspberry Pi Chatbot Frontend

A React-based frontend for the Raspberry Pi Chatbot system, built with TypeScript, Tailwind CSS, and the Bold Typography Design System.

## Features

- **User Selection**: Simple user selection interface for three hardcoded users (Harry, Ryan, Mom)
- **Conversation Management**: Create, switch between, and delete multiple conversations
- **Chat Interface**: Clean, typography-focused chat interface with message history
- **Document Upload**: Upload PDFs, images, and text files to the Processing Server
- **User Isolation**: Complete data isolation between users
- **Responsive Design**: Mobile-first design with drawer navigation on small screens
- **Accessibility**: WCAG AA compliant with proper ARIA labels and keyboard navigation

## Tech Stack

- **React 19** with TypeScript
- **React Router** for navigation
- **Tailwind CSS 4** for styling
- **Lucide React** for icons
- **Vite** for build tooling

## Project Structure

```
frontend/
├── src/
│   ├── components/
│   │   ├── ui/              # Reusable UI components (Button, Input, Container)
│   │   ├── UserSelection.tsx
│   │   ├── ConversationSidebar.tsx
│   │   ├── ChatInterface.tsx
│   │   ├── DocumentUpload.tsx
│   │   └── MainLayout.tsx
│   ├── contexts/
│   │   ├── UserContext.tsx          # User session management
│   │   └── ConversationContext.tsx  # Conversation state management
│   ├── lib/
│   │   └── api.ts           # API client for backend communication
│   ├── App.tsx              # Main app with routing
│   ├── main.tsx             # Entry point
│   └── index.css            # Global styles and design tokens
├── .env.example             # Environment variables template
└── package.json
```

## Setup

1. Install dependencies:
```bash
npm install
```

2. Create `.env` file from template:
```bash
cp .env.example .env
```

3. Configure API endpoints in `.env`:
```
VITE_RASPBERRY_PI_API=http://localhost:8001
VITE_PROCESSING_SERVER_API=http://localhost:8000
```

4. Start development server:
```bash
npm run dev
```

## Design System

The frontend follows the **Bold Typography Design System**, which emphasizes:

- **Typography as the primary visual element**
- **Extreme scale contrast** between headlines and body text
- **Sharp corners** (no border-radius)
- **Minimal color palette**: Dark background (#0A0A0A), light foreground (#FAFAFA), accent (#FF3D00)
- **Underlines as primary interactive affordance**
- **Fast, decisive animations** (150-300ms with cubic-bezier easing)

### Key Design Tokens

```css
--color-background: #0A0A0A
--color-foreground: #FAFAFA
--color-accent: #FF3D00
--color-muted: #1A1A1A
--color-border: #262626

--font-sans: "Inter Tight", "Inter", system-ui
--font-mono: "JetBrains Mono", "Fira Code", monospace

--letter-spacing-tighter: -0.06em
--letter-spacing-tight: -0.04em
--letter-spacing-wide: 0.05em
--letter-spacing-wider: 0.1em
```

## Components

### UserSelection
Full-screen centered layout with three user buttons. No authentication required.

### MainLayout
Split layout with:
- **ConversationSidebar**: 280px on desktop, drawer on mobile
- **Main content area**: Chat or Upload view

### ConversationSidebar
- User name and logout button
- "New Conversation" button
- Scrollable conversation list with timestamps
- Delete conversation functionality
- Active conversation highlighting

### ChatInterface
- Message list with user/assistant messages
- Timestamps in monospace font
- Source citations for assistant responses
- Chat input with send button
- Typing indicator during submission
- Auto-scroll to latest message

### DocumentUpload
- Drag-and-drop zone for file uploads
- File selection button
- Upload progress indicators
- Success/error states
- Recent uploads list with file metadata

## API Integration

### Raspberry Pi API (Port 8001)
- `POST /auth/select` - User selection
- `POST /auth/logout` - Logout
- `GET /conversations?user_id={id}` - List conversations
- `POST /conversations` - Create conversation
- `GET /conversations/{id}?user_id={id}` - Get conversation history
- `DELETE /conversations/{id}?user_id={id}` - Delete conversation
- `POST /query` - Submit query

### Processing Server API (Port 8000)
- `POST /upload` - Upload document with user_id

## Context Providers

### UserContext
Manages user session state:
- `session`: Current user session (null if not logged in)
- `selectUser(userId)`: Select a user and create session
- `logout()`: End current session
- `isLoading`: Loading state

### ConversationContext
Manages conversation state:
- `conversations`: List of user's conversations
- `currentConversation`: Active conversation
- `messages`: Messages in current conversation
- `createConversation()`: Create new conversation
- `selectConversation(id)`: Switch to conversation
- `deleteConversation(id)`: Delete conversation
- `addMessage(message)`: Add message to current conversation

## Accessibility

- **WCAG AA contrast ratios**: 18.1:1 (foreground/background)
- **Keyboard navigation**: All interactive elements accessible via keyboard
- **ARIA labels**: Proper labels on all buttons and inputs
- **Focus indicators**: 2px accent outline with 2px offset
- **Touch targets**: Minimum 44x44px on mobile
- **Screen reader support**: Proper semantic HTML and ARIA attributes

## Responsive Design

### Breakpoints
- Mobile: < 640px
- Tablet: 640px - 1024px
- Desktop: > 1024px

### Mobile Adaptations
- Sidebar becomes drawer with hamburger menu
- Typography scales down (text-4xl → text-5xl → text-6xl)
- Touch-friendly button sizes (h-20 for user selection)
- Stacked layouts for forms

## Build

```bash
npm run build
```

Output will be in `dist/` directory.

## Development

```bash
npm run dev      # Start dev server
npm run build    # Production build
npm run preview  # Preview production build
npm run lint     # Run ESLint
```

## Environment Variables

- `VITE_RASPBERRY_PI_API`: Raspberry Pi backend URL (default: http://localhost:8001)
- `VITE_PROCESSING_SERVER_API`: Processing Server URL (default: http://localhost:8000)

## Browser Support

- Modern browsers with ES2020+ support
- Chrome/Edge 90+
- Firefox 88+
- Safari 14+

## Notes

- The frontend assumes the backend APIs are running and accessible
- User sessions are managed in-memory (no persistence across page refreshes)
- All API errors are logged to console and displayed to users
- The design system prioritizes typography over decorative elements
- No authentication is required - users simply select their identity
