
import { useEffect, useState } from "react";
import "./App.css";

const API_URL = "http://127.0.0.1:8000";

const CATEGORIES = [
  "All",
  "Personal",
  "Education",
  "Career",
  "Skills",
  "Preferences",
  "Projects",
  "Goals",
];

function App() {
  // ==========================================
  // 1. APPLICATION STATE
  // ==========================================

  const [chats, setChats] = useState([]);
  const [activeChat, setActiveChat] = useState(null);
  const [currentView, setCurrentView] = useState("chat");

  const [memories, setMemories] = useState([]);
  const [selectedCategory, setSelectedCategory] = useState("All");
  const [editingMemory, setEditingMemory] = useState(null);

  const [message, setMessage] = useState("");
  const [sidebarOpen, setSidebarOpen] = useState(true);

  const [isTyping, setIsTyping] = useState(false);
  const [isLoadingChats, setIsLoadingChats] = useState(true);
  const [isLoadingMemories, setIsLoadingMemories] = useState(false);

  // ==========================================
  // 2. CURRENT CHAT AND FILTERED MEMORIES
  // ==========================================

  const currentChat = chats.find(
    (chat) => chat.id === activeChat
  );

  const messages = currentChat?.messages || [];

  const filteredMemories =
    selectedCategory === "All"
      ? memories
      : memories.filter(
          (memory) => memory.category === selectedCategory
        );

  // ==========================================
  // 3. LOAD CONVERSATIONS
  // ==========================================

  useEffect(() => {
    async function loadChats() {
      try {
        const response = await fetch(
          `${API_URL}/api/conversations`
        );

        if (!response.ok) {
          throw new Error("Could not load conversations.");
        }

        const data = await response.json();

        setChats(
          data.map((chat) => ({
            id: chat.id,
            dbId: chat.id,
            title: chat.title,
            messages: [],
          }))
        );
      } catch (error) {
        console.error("Chat history error:", error);
      } finally {
        setIsLoadingChats(false);
      }
    }

    loadChats();
  }, []);

  // ==========================================
  // 4. CREATE NEW CHAT
  // ==========================================

  function createNewChat() {
    setCurrentView("chat");
    setActiveChat(null);
    setMessage("");
    setIsTyping(false);
  }

  // ==========================================
  // 5. LOAD MEMORIES
  // ==========================================

  async function loadMemories() {
    setIsLoadingMemories(true);

    try {
      const response = await fetch(
        `${API_URL}/api/memories`
      );

      if (!response.ok) {
        throw new Error("Failed to load memories.");
      }

      const data = await response.json();

      const memoryList = Array.isArray(data)
        ? data
        : data.memories ?? [];

      setMemories(memoryList);
    } catch (error) {
      console.error("Memory loading error:", error);
      alert("Unable to load memories. Please try again.");
    } finally {
      setIsLoadingMemories(false);
    }
  }

  // ==========================================
  // 6. EDIT MEMORY
  // ==========================================

  function startEditingMemory(memory) {
    setEditingMemory({
      id: memory.id,
      content: memory.content,
      category: memory.category,
    });
  }

  // ==========================================
  // 7. SAVE UPDATED MEMORY
  // ==========================================

  async function saveMemory() {
    if (!editingMemory?.content.trim()) {
      alert("Memory content cannot be empty.");
      return;
    }

    try {
      const response = await fetch(
        `${API_URL}/api/memories/${editingMemory.id}`,
        {
          method: "PUT",
          headers: {
            "Content-Type": "application/json",
          },
          body: JSON.stringify({
            content: editingMemory.content,
            category: editingMemory.category,
          }),
        }
      );

      if (!response.ok) {
        const errorData = await response.json();

        throw new Error(
          errorData.detail || "Failed to update memory."
        );
      }

      setEditingMemory(null);

      await loadMemories();

      alert("Memory updated successfully!");
    } catch (error) {
      console.error("Memory update error:", error);
      alert(error.message);
    }
  }

  // ==========================================
  // 8. OPEN EXISTING CONVERSATION
  // ==========================================

  async function openChat(chatId) {
    const selectedChat = chats.find(
      (chat) => chat.id === chatId
    );

    if (!selectedChat) return;

    setCurrentView("chat");
    setActiveChat(chatId);
    setMessage("");

    if (!selectedChat.dbId) return;

    try {
      const response = await fetch(
        `${API_URL}/api/conversations/${selectedChat.dbId}`
      );

      if (!response.ok) {
        throw new Error("Could not load this conversation.");
      }

      const data = await response.json();

      setChats((previous) =>
        previous.map((chat) =>
          chat.id === chatId
            ? {
                ...chat,
                title: data.title,
                messages: data.messages,
              }
            : chat
        )
      );
    } catch (error) {
      console.error("Conversation loading error:", error);
      alert(error.message);
    }
  }

  // ==========================================
  // 9. SEND MESSAGE TO GOPAI
  // ==========================================

  async function sendMessage(event) {
    event.preventDefault();

    const text = message.trim();

    if (!text || isTyping) return;

    const chatId = activeChat || Date.now();
    const isNewChat = !activeChat;

    const userMessage = {
      id: Date.now(),
      role: "user",
      content: text,
    };

    const conversationHistory = isNewChat
      ? [userMessage]
      : [...messages, userMessage];

    setChats((previous) => {
      if (isNewChat) {
        return [
          {
            id: chatId,
            dbId: null,
            title:
              text.length > 30
                ? text.slice(0, 30) + "..."
                : text,
            messages: [userMessage],
          },
          ...previous,
        ];
      }

      return previous.map((chat) =>
        chat.id === chatId
          ? {
              ...chat,
              messages: [...chat.messages, userMessage],
            }
          : chat
      );
    });

    setActiveChat(chatId);
    setCurrentView("chat");
    setMessage("");
    setIsTyping(true);

    try {
      const selectedChat = chats.find(
        (chat) => chat.id === chatId
      );

      const response = await fetch(`${API_URL}/api/chat`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          conversation_id: isNewChat
            ? null
            : selectedChat?.dbId ?? null,

          messages: conversationHistory.map((item) => ({
            role: item.role,
            content: item.content,
          })),
        }),
      });

      if (!response.ok) {
        const errorData = await response.json();

        throw new Error(
          errorData.detail || "Something went wrong."
        );
      }

      const data = await response.json();

      setChats((previous) =>
        previous.map((chat) =>
          chat.id === chatId
            ? {
                ...chat,
                dbId: data.conversation_id,
                messages: [
                  ...chat.messages,
                  {
                    id: Date.now(),
                    role: "assistant",
                    content: data.reply,
                  },
                ],
              }
            : chat
        )
      );
    } catch (error) {
      console.error("Chat error:", error);

      setChats((previous) =>
        previous.map((chat) =>
          chat.id === chatId
            ? {
                ...chat,
                messages: [
                  ...chat.messages,
                  {
                    id: Date.now(),
                    role: "assistant",
                    content: `Sorry, I couldn't connect to GopAI. ${error.message}`,
                  },
                ],
              }
            : chat
        )
      );
    } finally {
      setIsTyping(false);
    }
  }

  // ==========================================
  // 10. APPLICATION UI
  // ==========================================

  return (
    <div className="app">

      {/* SIDEBAR */}

      {sidebarOpen && (
        <aside className="sidebar">

          <div className="sidebar-top">
            <div className="brand">
              <div className="brand-icon">G</div>
              <span>GopAI</span>
            </div>

            <button
              className="icon-button"
              onClick={() => setSidebarOpen(false)}
              aria-label="Close sidebar"
            >
              ‹
            </button>
          </div>

          <button
            className="new-chat-button"
            onClick={createNewChat}
          >
            <span>＋</span>
            <span>New chat</span>
          </button>

          <button
            className="new-chat-button"
            onClick={() => {
              setCurrentView("memories");
              setEditingMemory(null);
              loadMemories();
            }}
          >
            <span>🧠</span>
            <span>Memories</span>
          </button>

          {/* CHAT HISTORY */}

          <div className="sidebar-section">
            <p className="section-heading">YOUR CHATS</p>

            <div className="chat-list">
              {isLoadingChats ? (
                <p className="empty-history">
                  Loading conversations...
                </p>
              ) : chats.length === 0 ? (
                <p className="empty-history">
                  Your conversations will appear here.
                </p>
              ) : (
                chats.map((chat) => (
                  <button
                    key={chat.id}
                    className={`history-item ${
                      activeChat === chat.id ? "active" : ""
                    }`}
                    onClick={() => openChat(chat.id)}
                  >
                    <span className="history-icon">◷</span>

                    <span className="history-title">
                      {chat.title}
                    </span>
                  </button>
                ))
              )}
            </div>
          </div>

          {/* USER PROFILE */}

          <div className="sidebar-bottom">
            <div className="user-profile">
              <div className="avatar">G</div>

              <div className="user-details">
                <strong>Gopal</strong>
                <span>Personal workspace</span>
              </div>

              <span className="profile-menu">•••</span>
            </div>
          </div>

        </aside>
      )}

      {/* MAIN CONTENT */}

      <main className="main">

        {/* TOP BAR */}

        <header className="topbar">
          <div className="topbar-left">

            {!sidebarOpen && (
              <button
                className="icon-button"
                onClick={() => setSidebarOpen(true)}
                aria-label="Open sidebar"
              >
                ☰
              </button>
            )}

            <span className="mobile-brand">GopAI</span>
            <span className="model-label">AI Assistant</span>
            <span className="model-chevron">⌄</span>

          </div>

          <button
            className="share-button"
            onClick={() =>
              alert("Sharing will be added later.")
            }
          >
            <span>↗</span> Share
          </button>
        </header>

        {/* CONVERSATION AND MEMORIES */}

        <section className="conversation">

          {/* MEMORIES DASHBOARD */}

          {currentView === "memories" ? (

            <div className="memories-dashboard">

              <h1>Your Memories</h1>

              <p>
                Facts and information GopAI has remembered
                from your conversations.
              </p>

              {/* CATEGORY FILTERS */}

              <div className="memory-filters">
                {CATEGORIES.map((category) => (
                  <button
                    key={category}
                    className={`memory-filter ${
                      selectedCategory === category
                        ? "active"
                        : ""
                    }`}
                    onClick={() =>
                      setSelectedCategory(category)
                    }
                  >
                    {category}
                  </button>
                ))}
              </div>

              {/* MEMORY CARDS */}

              {isLoadingMemories ? (
                <p>Loading memories...</p>

              ) : filteredMemories.length === 0 ? (
                <p>No memories saved yet.</p>

              ) : (

                <div className="memories-grid">

                  {filteredMemories.map((memory) => (

                    <div
                      className="memory-card"
                      key={memory.id}
                    >

                      <span className="memory-category">
                        {memory.category}
                      </span>

                      {/* EDIT MODE */}

                      {editingMemory?.id === memory.id ? (

                        <div className="memory-edit-form">

                          <textarea
                            value={editingMemory.content}
                            onChange={(event) =>
                              setEditingMemory({
                                ...editingMemory,
                                content: event.target.value,
                              })
                            }
                          />

                          <select
                            value={editingMemory.category}
                            onChange={(event) =>
                              setEditingMemory({
                                ...editingMemory,
                                category: event.target.value,
                              })
                            }
                          >
                            {CATEGORIES.slice(1).map(
                              (category) => (
                                <option
                                  key={category}
                                  value={category}
                                >
                                  {category}
                                </option>
                              )
                            )}
                          </select>

                          <div className="memory-actions">

                            <button
                              onClick={saveMemory}
                            >
                              Save
                            </button>

                            <button
                              onClick={() =>
                                setEditingMemory(null)
                              }
                            >
                              Cancel
                            </button>

                          </div>

                        </div>

                      ) : (

                        /* NORMAL MEMORY MODE */

                        <>
                          <p>{memory.content}</p>

                          <div className="memory-actions">
                            <button
                              onClick={() =>
                                startEditingMemory(memory)
                              }
                            >
                              Edit
                            </button>
                          </div>
                        </>

                      )}

                    </div>

                  ))}

                </div>

              )}

            </div>

          ) : (

            /* CHAT WELCOME SCREEN OR MESSAGES */

            messages.length === 0 ? (

              <div className="welcome-screen">

                <div className="welcome-logo">G</div>

                <h1>What can I help with?</h1>

                <p className="welcome-subtitle">
                  Your ideas, questions and creativity start here.
                </p>

                <div className="suggestion-grid">

                  <button
                    className="suggestion-card"
                    onClick={() =>
                      setMessage(
                        "Explain how artificial intelligence works."
                      )
                    }
                  >
                    <span className="suggestion-icon">✧</span>

                    <span>
                      <strong>Learn something</strong>
                      <small>
                        Explain a complex topic simply
                      </small>
                    </span>
                  </button>

                  <button
                    className="suggestion-card"
                    onClick={() =>
                      setMessage(
                        "Help me write a professional email."
                      )
                    }
                  >
                    <span className="suggestion-icon">✎</span>

                    <span>
                      <strong>Write anything</strong>
                      <small>
                        Create emails, notes and content
                      </small>
                    </span>
                  </button>

                  <button
                    className="suggestion-card"
                    onClick={() =>
                      setMessage(
                        "Help me debug a Python program."
                      )
                    }
                  >
                    <span className="suggestion-icon">⌘</span>

                    <span>
                      <strong>Code with me</strong>
                      <small>
                        Debug and understand code
                      </small>
                    </span>
                  </button>

                  <button
                    className="suggestion-card"
                    onClick={() =>
                      setMessage(
                        "Give me ideas for a new project."
                      )
                    }
                  >
                    <span className="suggestion-icon">◇</span>

                    <span>
                      <strong>Explore ideas</strong>
                      <small>
                        Brainstorm your next project
                      </small>
                    </span>
                  </button>

                </div>

              </div>

            ) : (

              /* CHAT MESSAGE LIST */

              <div className="message-list">

                {messages.map((item) => (

                  <div
                    key={item.id}
                    className={`message-row ${item.role}`}
                  >

                    {item.role === "assistant" && (
                      <div className="message-avatar">G</div>
                    )}

                    <div className="message-content">
                      {item.content}
                    </div>

                  </div>

                ))}

                {isTyping && (
                  <div className="message-row assistant">

                    <div className="message-avatar">G</div>

                    <div className="typing-indicator">
                      <span />
                      <span />
                      <span />
                    </div>

                  </div>
                )}

              </div>

            )

          )}

        </section>

        {/* MESSAGE COMPOSER */}

        <footer className="composer-area">

          <form
            className="composer"
            onSubmit={sendMessage}
          >

            <textarea
              value={message}
              onChange={(event) =>
                setMessage(event.target.value)
              }
              onKeyDown={(event) => {
                if (
                  event.key === "Enter" &&
                  !event.shiftKey
                ) {
                  event.preventDefault();
                  sendMessage(event);
                }
              }}
              placeholder="Message GopAI..."
              rows="1"
              aria-label="Message GopAI"
            />

            <div className="composer-actions">

              <span className="composer-hint">
                AI assistant
              </span>

              <button
                type="submit"
                className="send-button"
                disabled={!message.trim() || isTyping}
                aria-label="Send message"
              >
                ↑
              </button>

            </div>

          </form>

          <p className="disclaimer">
            GopAI can make mistakes. Check important information.
          </p>

        </footer>

      </main>
    </div>
  );
}

export default App;
