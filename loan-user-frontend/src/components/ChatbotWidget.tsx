import React, { useState, useRef, useEffect } from 'react';
import {
  Box,
  Button,
  Fab,
  Paper,
  TextField,
  IconButton,
  Typography,
  CircularProgress,
  Fade,
  Divider,
  Tooltip,
} from '@mui/material';
import ChatIcon from '@mui/icons-material/Chat';
import CloseIcon from '@mui/icons-material/Close';
import SendIcon from '@mui/icons-material/Send';
import MicIcon from '@mui/icons-material/Mic';
import MicOffIcon from '@mui/icons-material/MicOff';
import FactCheckOutlinedIcon from '@mui/icons-material/FactCheckOutlined';
import ArrowBackIcon from '@mui/icons-material/ArrowBack';
import { useDispatch } from 'react-redux';
import { silentFetchLoans } from '../store/slices/loanSlice';
import { silentFetchUsers } from '../store/slices/userSlice';
import { chatApiUrl as API_URL, metricsApi } from '../services/metrics';
import {
  chatReply, readCitations, readSearchOptions, strategyLabels,
  type ChatMessage, type SearchOptions, type SearchStrategy,
} from '../services/chat';
import PolicySources from './PolicySources';
import FinancialSources from './FinancialSources';
import RetrievalDetails from './RetrievalDetails';
import FileReview from './FileReview';
import EvidenceReview from './EvidenceReview';
import ReviewPanel from './ApplicationReview';
import { readSamples, type Sample } from '../services/review';
import { readRetrieval } from '../services/retrieval';
import {
  financialAgency, financialHeading, financialLabel, isFinancialSource, readFinancial, type FinancialSource,
} from '../services/financial';
import { AppDispatch } from '../store';

// Add type definitions for Web Speech API
interface SpeechRecognitionEvent extends Event {
  results: {
    [index: number]: {
      [index: number]: {
        transcript: string;
      };
    };
  };
}

interface SpeechRecognitionErrorEvent extends Event {
  error: string;
}

interface SpeechRecognition extends EventTarget {
  continuous: boolean;
  interimResults: boolean;
  lang: string;
  start(): void;
  stop(): void;
  onresult: (event: SpeechRecognitionEvent) => void;
  onerror: (event: SpeechRecognitionErrorEvent) => void;
  onend: () => void;
}

declare global {
  interface Window {
    SpeechRecognition: new () => SpeechRecognition;
    webkitSpeechRecognition: new () => SpeechRecognition;
  }
}

interface Submission {
  id: string;
  text: string;
  created: number;
  strategy?: SearchStrategy;
  source?: FinancialSource;
}

const CHAT_KEY = 'loan-chat-v1';

function initialChat(): { id: string; messages: ChatMessage[]; source?: FinancialSource } {
  try {
    const chat = JSON.parse(sessionStorage.getItem(CHAT_KEY) ?? 'null');
    if (typeof chat?.id === 'string' && Date.now() - chat.savedAt < 3600000 && Array.isArray(chat.messages)) {
      const messages: ChatMessage[] = [];
      for (const msg of chat.messages.slice(-20)) {
        if (typeof msg?.text !== 'string' || (msg.sender !== 'user' && msg.sender !== 'bot')) continue;
        const citations = msg.sender === 'bot' ? readCitations(msg.citations) : undefined;
        const policyAsOf = citations && typeof msg.policyAsOf === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(msg.policyAsOf)
          ? msg.policyAsOf : undefined;
        const financial = msg.sender === 'bot' ? readFinancial(msg.financial) : undefined;
        const retrieval = msg.sender === 'bot' && (!msg.citations || citations) && (!msg.financial || financial)
          ? readRetrieval(msg.retrieval, citations, financial, policyAsOf) : undefined;
        const text = financial ? financialHeading(financial) : msg.text;
        messages.push({ sender: msg.sender, text, citations, policyAsOf, financial, retrieval });
      }
      return { id: chat.id, messages, source: isFinancialSource(chat.source) ? chat.source : undefined };
    }
  } catch {
    // Ignore malformed or unavailable tab storage.
  }
  return { id: crypto.randomUUID(), messages: [] };
}

const ChatbotWidget: React.FC = () => {
  const [open, setOpen] = useState(false);
  const [inputText, setInputText] = useState('');
  const [initial] = useState(initialChat);
  const [sessionId, setSessionId] = useState<string>(initial.id);
  const [chatHistory, setChatHistory] = useState<ChatMessage[]>(initial.messages);
  const [retry, setRetry] = useState<Submission | null>(null);
  const [options, setOptions] = useState<SearchOptions>();
  const [sources, setSources] = useState<FinancialSource[]>([]);
  const [samples, setSamples] = useState<Sample[]>([]);
  const [reviewSources, setReviewSources] = useState<FinancialSource[]>([]);
  const [reviewing, setReviewing] = useState<'live' | 'sample' | null>(null);
  const [reviewReady, setReviewReady] = useState(false);
  const [reviewBusy, setReviewBusy] = useState(false);
  const [source, setSource] = useState<FinancialSource | undefined>(initial.source);
  const sourceUnavailable = source !== undefined && !sources.includes(source);
  const drafts = useRef<Partial<Record<FinancialSource | 'loan', string>>>({});
  const [choice, setChoice] = useState<SearchStrategy>();
  const strategy = !source && options ? (choice ?? options.default) : undefined;
  const sending = useRef(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [isListening, setIsListening] = useState(false);
  const chatEndRef = useRef<HTMLDivElement>(null);
  const latestExtract = useRef<HTMLDivElement>(null);
  const recognitionRef = useRef<SpeechRecognition | null>(null);
  const dispatch = useDispatch<AppDispatch>();

  useEffect(() => {
    if (!open) return;
    const controller = new AbortController();
    const timer = window.setTimeout(() => controller.abort(), 5000);
    let closed = false;
    async function discoverReviews() {
      let available: Sample[] = [];
      let publicSources: FinancialSource[] = [];
      try {
        const [response, live] = await Promise.all(['/review/scenarios', '/review/sources'].map(
          path => fetch(API_URL + path, { signal: controller.signal })));
        if (live.ok) {
          const value = await live.json();
          if (!Array.isArray(value) || !value.every(isFinancialSource)) return;
          publicSources = [...new Set(value)];
        } else if (live.status !== 404) return;
        if (!publicSources.length && response.ok) available = readSamples(await response.json());
      } catch {
        // Older services and unavailable review routes leave ordinary chat intact.
      } finally {
        window.clearTimeout(timer);
        if (!closed) {
          setSamples(available);
          setReviewSources(publicSources);
          setReviewReady(true);
        }
      }
    }
    void discoverReviews();
    return () => {
      closed = true;
      controller.abort();
      window.clearTimeout(timer);
    };
  }, [open]);

  useEffect(() => {
    if (!open) return;
    const controller = new AbortController();
    const timer = window.setTimeout(() => controller.abort(), 5000);
    fetch(API_URL + '/financial/sources', { signal: controller.signal })
      .then(response => response.ok ? response.json() : [])
      .then(value => {
        if (!controller.signal.aborted) {
          setSources(Array.isArray(value) && value.every(isFinancialSource) ? [...new Set(value)] : []);
        }
      })
      .catch(() => {
        if (!controller.signal.aborted) setSources([]);
      })
      .finally(() => window.clearTimeout(timer));
    return () => {
      controller.abort();
      window.clearTimeout(timer);
    };
  }, [open]);

  useEffect(() => {
    if (!open || options) return;
    const controller = new AbortController();
    const timer = window.setTimeout(() => controller.abort(), 5000);
    async function loadOptions() {
      try {
        const response = await fetch(`${API_URL}/policy/search-strategies`, { signal: controller.signal });
        if (!response.ok) return;
        const available = readSearchOptions(await response.json());
        if (available && !controller.signal.aborted) setOptions(available);
      } catch {
        // The optional selector must never block chat on an older or unavailable service.
      } finally {
        window.clearTimeout(timer);
      }
    }
    void loadOptions();
    return () => {
      controller.abort();
      window.clearTimeout(timer);
    };
  }, [open, options]);

  useEffect(() => {
    if (!open) return;
    // Long extracts must open at the edition and historical warning.
    if (latestExtract.current) {
      latestExtract.current.scrollIntoView({ block: 'start' });
    } else {
      chatEndRef.current?.scrollIntoView({ behavior: 'smooth' });
    }
  }, [chatHistory, open, reviewing]);

  useEffect(() => {
    // Initialize speech recognition
    if ('SpeechRecognition' in window || 'webkitSpeechRecognition' in window) {
      const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
      recognitionRef.current = new SpeechRecognition();
      recognitionRef.current.continuous = false;
      recognitionRef.current.interimResults = false;
      recognitionRef.current.lang = 'en-US';

      recognitionRef.current.onresult = (event: SpeechRecognitionEvent) => {
        const transcript = event.results[0][0].transcript;
        setInputText(transcript);
        setIsListening(false);
      };

      recognitionRef.current.onerror = (event: SpeechRecognitionErrorEvent) => {
        console.error('Speech recognition error:', event.error);
        setIsListening(false);
      };

      recognitionRef.current.onend = () => {
        setIsListening(false);
      };
    }

    return () => {
      if (recognitionRef.current) {
        recognitionRef.current.stop();
      }
    };
  }, []);

  useEffect(() => {
    try {
      sessionStorage.setItem(CHAT_KEY, JSON.stringify({
        id: sessionId, source, messages: chatHistory.slice(-20), savedAt: Date.now(),
      }));
    } catch {
      // The conversation can still run in memory if the browser blocks storage.
    }
  }, [sessionId, chatHistory, source]);

  const handleNewChat = async () => {
    setReviewing(null);
    setReviewBusy(false);
    setRetry(null);
    setChoice(undefined);
    setSource(undefined);
    drafts.current = {};
    setSessionId(crypto.randomUUID());
    setChatHistory([]);
    setInputText('');
    setError(null);
    try {
      const response = await fetch(`${API_URL}/sessions/${sessionId}`, { method: 'DELETE' });
      if (!response.ok) throw new Error('Reset failed');
    } catch {
      setError('New chat started. Could not clear the old session on the server.');
    }
  };

  const handleToggle = () => {
    setReviewReady(false);
    setOpen((prev) => !prev);
  };

  const handleInputChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    setInputText(e.target.value);
  };

  const handleSend = async (previous?: Submission) => {
    if (sending.current || sourceUnavailable || (!previous && !inputText.trim())) return;
    if (previous && Date.now() - previous.created >= 3600000) {
      setRetry(null);
      setError('Retry expired. Check current records before making a new request.');
      return;
    }
    const submission = previous ?? { id: crypto.randomUUID(), text: inputText, created: Date.now(), strategy, source };
    sending.current = true;
    setRetry(null);
    if (!previous) {
      setChatHistory((prev) => [...prev, { sender: 'user', text: submission.text }]);
      setInputText('');
    }
    setLoading(true);
    setError(null);
    try {
      const response = await fetch(`${API_URL}/process/structured`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          accept: 'application/json',
        },
        body: JSON.stringify({
          text: submission.text, session_id: sessionId, request_id: submission.id,
          search_strategy: submission.strategy, financial_source: submission.source,
        }),
      });
      if (response.status === 422 && submission.source) {
        setError('Document search unavailable. Check the source settings or shorten your question.');
        setInputText(submission.text);
        return;
      }
      if (response.status === 422 && submission.strategy &&
          (await response.json()).detail === 'This policy search strategy is disabled.') {
        setChoice(undefined);
        setOptions(undefined);
        setError('That search strategy is no longer available. Check the choices and send a new message.');
        return;
      }
      if (response.status === 409) {
        setError('This request ID is already in use. Check records before sending a new message.');
        return;
      }
      if (!response.ok) throw new Error('API error');
      const reply = chatReply(await response.json(), submission.source, submission.strategy);
      setChatHistory((prev) => [
        ...prev,
        previous && !submission.source
          ? { ...reply, text: 'Reply to your earlier request. Check the dashboard for current records.\n' + reply.text }
          : reply,
      ]);
      if (!submission.source) {
        dispatch(silentFetchLoans());
        dispatch(silentFetchUsers());
      }
    } catch {
      setRetry(submission);
      setError('Failed to get response.');
      setChatHistory((prev) => [
        ...prev,
        { sender: 'bot', text: submission.source ? 'No document result received.'
          : 'No reply received. Check the current records before retrying any changes.' },
      ]);
    } finally {
      dispatch(metricsApi.util.invalidateTags(['Metrics']));
      sending.current = false;
      setLoading(false);
    }
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLInputElement>) => {
    if (e.key === 'Enter' && !loading && !e.nativeEvent.isComposing && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };

  const toggleListening = () => {
    if (!recognitionRef.current) {
      setError('Speech recognition is not supported in your browser.');
      return;
    }

    if (isListening) {
      recognitionRef.current.stop();
    } else {
      try {
        recognitionRef.current.start();
        setIsListening(true);
        setError(null); // Clear any previous errors
      } catch (error) {
        console.error('Error starting speech recognition:', error);
        setError('Failed to start voice recognition. Please try again.');
      }
    }
  };

  const reviewProps = {
    sessionId,
    ready: reviewReady,
    onBusy: setReviewBusy,
    onCancelledTransfer: () => {
      setRetry(null);
      setChatHistory(prev => [...prev, { sender: 'bot', text: 'File review cancelled the pending transfer. No loans moved.' }]);
    },
  };

  return (
    <Box
      sx={{
        position: 'fixed',
        bottom: 24,
        right: 24,
        zIndex: 1300,
        display: 'flex',
        flexDirection: 'column',
        alignItems: 'flex-end',
      }}
    >
      <Fade in={!open}>
        <Fab
          color="primary"
          aria-label="Open chatbot"
          onClick={handleToggle}
          sx={{ boxShadow: 6 }}
        >
          <ChatIcon />
        </Fab>
      </Fade>
      <Fade in={open}>
        <Paper
          elevation={8}
          sx={{
            width: 'min(600px, calc(100vw - 48px))',
            height: 'min(700px, calc(100dvh - 48px))',
            p: 0,
            display: open ? 'flex' : 'none',
            flexDirection: 'column',
            position: 'relative',
            mt: 2,
          }}
          aria-label="Chatbot window"
        >
          <Box
            sx={{
              p: 2,
              pb: 1,
              borderBottom: '1px solid #eee',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between',
              '@media (max-width: 400px)': {
                px: 0.75, pt: 1, '& .MuiTypography-h6': { fontSize: 16 },
                '& .MuiButton-root': { minWidth: 0, px: 0.5, whiteSpace: 'nowrap' },
              },
            }}
          >
            {reviewing ? (
              <Button size="small" startIcon={<ArrowBackIcon />} disabled={reviewBusy}
                onClick={() => setReviewing(null)} sx={{ mr: 'auto' }}>Back to chat</Button>
            ) : <>
              <Typography variant="h6" sx={{ flex: 1 }}>Chatbot</Typography>
              {!source && reviewReady && (samples.length > 0 || reviewSources.length > 0) && (
                <Button size="small" disabled={loading || isListening} onClick={() => setReviewing(reviewSources.length ? 'live' : 'sample')}
                  startIcon={<FactCheckOutlinedIcon />} sx={{ '& .MuiButton-startIcon': { display: { xs: 'none', sm: 'inherit' } } }}>
                  Review file
                </Button>
              )}
            </>}
            <Button size="small" disabled={loading || isListening} onClick={handleNewChat}>
              New Chat
            </Button>
            <IconButton aria-label="Close chatbot" onClick={handleToggle}>
              <CloseIcon />
            </IconButton>
          </Box>
          {reviewing ? (
            <ReviewPanel key={sessionId} live={reviewing === 'live'} busy={reviewBusy} {...reviewProps}>
              {reviewing === 'live'
                ? <EvidenceReview choices={reviewSources} {...reviewProps} />
                : <FileReview choices={samples} {...reviewProps} />}
            </ReviewPanel>
          ) : <>
          {(sources.length > 0 || source) && (
            <Box sx={{ px: 2, py: 1.5, borderBottom: 1, borderColor: 'divider' }}>
              <TextField
                id="chat-source" label="Chat source" select fullWidth size="small"
                value={source ?? ''}
                onChange={event => {
                  const value = event.target.value;
                  const next = isFinancialSource(value) ? value : undefined;
                  // Never carry an unsent draft between loan actions and public searches.
                  drafts.current[source ?? 'loan'] = inputText;
                  setInputText(drafts.current[next ?? 'loan'] ?? '');
                  setSource(next);
                  setRetry(null);
                  setError(null);
                }}
                disabled={loading || isListening}
                slotProps={{ select: { native: true }, inputLabel: { shrink: true } }}
                error={sourceUnavailable}
                helperText={source && <>
                  <Box component="span" sx={{ display: 'block', fontWeight: 600 }}>{financialAgency(source)}</Box>
                  {sourceUnavailable
                    ? 'This source is unavailable. Choose another source or reopen chat to check again.'
                    : 'Read only · Each question runs a paid search. Use public information only.'}
                </>}
              >
                <option value="">Loan assistant</option>
                {sourceUnavailable && (
                  <option disabled value={source} aria-label={financialLabel(source)}>{financialLabel(source, true)}</option>
                )}
                {[...new Set(sources.map(financialAgency))].map(agency => (
                  <optgroup key={agency} label={agency}>
                    {sources.filter(item => financialAgency(item) === agency).map(item => (
                      <option key={item} value={item} aria-label={financialLabel(item)}>{financialLabel(item, true)}</option>
                    ))}
                  </optgroup>
                ))}
              </TextField>
            </Box>
          )}
          <Box
            sx={{
              flex: 1,
              overflowY: 'auto',
              px: 2,
              py: 1,
              bgcolor: '#fafbfc',
            }}
            tabIndex={0}
            aria-label="Chat history"
          >
            {chatHistory.length === 0 && (
              <Typography variant="body2" color="text.secondary" sx={{ mt: 2 }}>
                {source === 'historical_manual' ? 'Search the archived 2017 VA manual, sections 2.05 and 2.06.'
                  : source ? 'Search Regulation X sections 1024.30, 1024.31 and 1024.40. Answers quote the 2023 edition.'
                  : 'Ask about loans or availability. This chat remembers the last 10 exchanges.'}
              </Typography>
            )}
            {chatHistory.map((msg, idx) => (
              <Box
                key={idx}
                ref={msg.financial && idx === chatHistory.length - 1 ? latestExtract : undefined}
                sx={{
                  display: 'flex',
                  justifyContent: msg.sender === 'user' ? 'flex-end' : 'flex-start',
                  mb: 1,
                }}
              >
                <Box
                  sx={{
                    bgcolor: msg.sender === 'user' ? 'primary.main' : 'grey.200',
                    color: msg.sender === 'user' ? 'primary.contrastText' : 'text.primary',
                    px: 2,
                    py: 1,
                    borderRadius: 2,
                    maxWidth: msg.citations || msg.financial || msg.retrieval ? '100%' : '80%',
                    width: msg.retrieval ? '100%' : undefined,
                    minWidth: 0,
                    fontSize: 15,
                    whiteSpace: 'pre-wrap',
                    wordBreak: 'break-word',
                    overflowWrap: 'break-word',
                    fontFamily: msg.sender === 'bot' && !msg.citations && !msg.financial && !msg.retrieval
                      ? 'monospace' : 'inherit',
                  }}
                >
                  {msg.sender === 'bot' ? <pre style={{ margin: 0, font: 'inherit', whiteSpace: 'pre-wrap', wordBreak: 'break-word' }}>{msg.text}</pre> : msg.text}
                  {msg.citations && <PolicySources citations={msg.citations} />}
                  {msg.financial && <FinancialSources evidence={msg.financial} />}
                  {msg.retrieval && <RetrievalDetails details={msg.retrieval} />}
                </Box>
              </Box>
            ))}
            <div ref={chatEndRef} />
          </Box>
          <Divider />
          {options && !source && (
            <Box sx={{ px: 1.5, pt: 1.5 }}>
              <TextField
                id="chat-search-strategy"
                label="Search strategy"
                select
                fullWidth
                size="small"
                value={strategy}
                onChange={event => setChoice(options.strategies.find(item => item === event.target.value))}
                slotProps={{ select: { native: true }, inputLabel: { shrink: true } }}
                helperText="Applies to document questions only."
                disabled={loading}
              >
                {options.strategies.map(item => (
                  <option key={item} value={item}>{strategyLabels[item]}</option>
                ))}
              </TextField>
            </Box>
          )}
          <Box sx={{ display: 'flex', alignItems: 'center', p: 1.5, gap: 1 }}>
            <TextField
              multiline={!!source}
              maxRows={source ? 4 : undefined}
              value={inputText}
              onChange={handleInputChange}
              onKeyDown={handleKeyDown}
              placeholder={isListening ? "Listening... Speak now" : "Type your message or use voice input..."}
              size="small"
              fullWidth
              aria-label="Type your message"
              disabled={loading}
              autoFocus={open}
              autoComplete="off"
              name="chatbot-input-unique"
              sx={{
                '& .MuiInputBase-root': {
                  transition: 'all 0.3s ease',
                  ...(isListening && {
                    backgroundColor: 'rgba(255, 0, 0, 0.05)',
                    borderColor: 'error.main',
                  }),
                },
              }}
            />
            <Tooltip title={isListening ? "Stop listening" : "Start voice input"}>
              <IconButton
                color={isListening ? 'error' : 'primary'}
                aria-label={isListening ? 'Stop voice input' : 'Start voice input'}
                onClick={toggleListening}
                disabled={loading}
                sx={{
                  transition: 'all 0.3s ease',
                  ...(isListening && {
                    animation: 'pulse 1.5s infinite',
                    '@keyframes pulse': {
                      '0%': {
                        transform: 'scale(1)',
                      },
                      '50%': {
                        transform: 'scale(1.1)',
                      },
                      '100%': {
                        transform: 'scale(1)',
                      },
                    },
                  }),
                }}
              >
                {isListening ? <MicOffIcon /> : <MicIcon />}
              </IconButton>
            </Tooltip>
            <IconButton
              color="primary"
              aria-label="Send message"
              onClick={() => handleSend()}
              disabled={loading || sourceUnavailable || !inputText.trim()}
            >
              {loading ? <CircularProgress size={22} /> : <SendIcon />}
            </IconButton>
          </Box>
          {retry && (
            <Button size="small" onClick={() => handleSend(retry)} disabled={loading || isListening || sourceUnavailable}>
              Retry last message
            </Button>
          )}
          {error && (
            <Typography color="error" variant="caption" sx={{ px: 2, pb: 1 }}>
              {error}
            </Typography>
          )}
          </>}
        </Paper>
      </Fade>
    </Box>
  );
};

export default ChatbotWidget;
