import React, { useCallback, useEffect, useRef, useState } from 'react';
import Notification from './components/Notification.jsx';
import QuestionForm from './components/QuestionForm.jsx';
import QuestionPaper from './components/QuestionPaper.jsx';
import {
  approveQuestion,
  extractErrorMessage,
  generateQuestionPaper,
  getHealth,
  getSubjectsAndUnits,
  rejectQuestion,
  swapQuestion,
} from './services/api.js';

export default function App() {
  const [health, setHealth] = useState(null);
  const [subjectsData, setSubjectsData] = useState([]);
  const [paperMeta, setPaperMeta] = useState(null);
  const [questions, setQuestions] = useState([]);
  const [warnings, setWarnings] = useState([]);
  const [syllabusText, setSyllabusText] = useState('');

  const [isGenerating, setIsGenerating] = useState(false);
  const [swappingId, setSwappingId] = useState(null);
  const [reviewingId, setReviewingId] = useState(null);
  const [notifications, setNotifications] = useState([]);

  const nextNoteId = useRef(1);

  const pushNotification = useCallback((type, title, message) => {
    const id = nextNoteId.current++;
    setNotifications((prev) => [{ id, type, title, message }, ...prev].slice(0, 4));
  }, []);

  const dismissNotification = useCallback((id) => {
    setNotifications((prev) => prev.filter((item) => item.id !== id));
  }, []);

  const refreshSystemData = useCallback(async () => {
    try {
      const [healthData, subjects] = await Promise.all([getHealth(), getSubjectsAndUnits()]);
      setHealth(healthData);
      setSubjectsData(subjects);
    } catch {
      setHealth({ status: 'offline', database_connected: false, gemini_configured: false });
    }
  }, []);

  useEffect(() => {
    refreshSystemData();
  }, [refreshSystemData]);

  async function handleGenerate(formPayload) {
    setIsGenerating(true);
    setWarnings([]);

    try {
      const data = await generateQuestionPaper(formPayload);

      setPaperMeta({
        subject: data.subject,
        unit: data.unit,
        difficulty: data.difficulty,
        marksPerQuestion: data.marks_per_question,
        requestedCount: data.requested_count,
      });
      setQuestions(data.questions || []);
      setWarnings(data.warnings || []);

      if ((data.questions || []).length === 0) {
        pushNotification('warning', 'No questions returned', data.message);
      } else if (data.warnings && data.warnings.length > 0) {
        pushNotification('warning', 'Paper generated with notices', data.message);
      } else {
        pushNotification('success', 'Question paper ready', data.message);
      }

      refreshSystemData();
    } catch (error) {
      pushNotification(
        'error',
        'Generation failed',
        extractErrorMessage(error, 'Could not generate the question paper.')
      );
    } finally {
      setIsGenerating(false);
    }
  }

  async function handleSwap(targetQuestion) {
    setSwappingId(targetQuestion.id);

    try {
      const payload = {
        current_question_id: targetQuestion.id,
        subject: targetQuestion.subject,
        unit: targetQuestion.unit,
        marks: targetQuestion.marks,
        difficulty: targetQuestion.difficulty,
        syllabus_text: syllabusText.trim(),
        exclude_ids: questions.map((q) => q.id),
        exclude_questions: questions.map((q) => q.question),
      };

      const data = await swapQuestion(payload);

      if (!data.success || !data.question) {
        pushNotification(
          'warning',
          'Could not swap question',
          data.message || 'No different replacement question was found. Original question retained.'
        );
        return;
      }

      // Replace ONLY the targeted question by ID so every other question stays untouched
      setQuestions((prev) =>
        prev.map((item) => (item.id === targetQuestion.id ? data.question : item))
      );

      pushNotification(
        data.replacement_source === 'ai_generated' ? 'info' : 'success',
        data.replacement_source === 'ai_generated'
          ? 'Swapped with AI question'
          : 'Question swapped',
        data.message
      );

      refreshSystemData();
    } catch (error) {
      pushNotification(
        'error',
        'Swap failed',
        extractErrorMessage(
          error,
          'An error occurred while swapping this question. Original question retained.'
        )
      );
    } finally {
      setSwappingId(null);
    }
  }

  async function handleApprove(targetQuestion) {
    setReviewingId(targetQuestion.id);

    try {
      const data = await approveQuestion(targetQuestion.id);
      if (data.question) {
        setQuestions((prev) =>
          prev.map((item) => (item.id === targetQuestion.id ? data.question : item))
        );
      }
      pushNotification('success', 'Question approved', data.message);
      refreshSystemData();
    } catch (error) {
      pushNotification(
        'error',
        'Approval failed',
        extractErrorMessage(error, 'Could not approve this AI-generated question.')
      );
    } finally {
      setReviewingId(null);
    }
  }

  async function handleReject(targetQuestion) {
    setReviewingId(targetQuestion.id);

    try {
      const data = await rejectQuestion(targetQuestion.id);
      setQuestions((prev) => prev.filter((item) => item.id !== targetQuestion.id));
      pushNotification('info', 'Question rejected', data.message);
      refreshSystemData();
    } catch (error) {
      pushNotification(
        'error',
        'Rejection failed',
        extractErrorMessage(error, 'Could not reject this AI-generated question.')
      );
    } finally {
      setReviewingId(null);
    }
  }

  return (
    <div className="app-shell">
      <header className="app-header no-print">
        <div className="app-header__inner">
          <div className="brand">
            <div className="brand__mark" aria-hidden="true">
              P
            </div>
            <div>
              <h1 className="brand__title">Paper Craft AI</h1>
              <p className="brand__tagline">
                Structured question papers from your bank &amp; syllabus notes
              </p>
            </div>
          </div>

          <div className="status-pills" aria-label="System status">
            {health?.status === 'ok' ? (
              <>
                <span className="status-pill status-pill--ok">
                  <span className="dot" /> {health.approved_questions} Bank Qs
                </span>
                <span
                  className={`status-pill ${
                    health.gemini_configured ? 'status-pill--ok' : 'status-pill--warn'
                  }`}
                >
                  <span className="dot" />
                  {health.gemini_configured ? 'Gemini Ready' : 'Gemini Key Missing'}
                </span>
              </>
            ) : (
              <span className="status-pill status-pill--error">
                <span className="dot" /> Backend Offline
              </span>
            )}
          </div>
        </div>
      </header>

      <main className="app-main">
        <Notification notifications={notifications} onDismiss={dismissNotification} />

        <div className="workspace-grid">
          <aside className="workspace-sidebar">
            <QuestionForm
              onGenerate={handleGenerate}
              isGenerating={isGenerating}
              subjectsData={subjectsData}
              geminiConfigured={health ? health.gemini_configured : null}
              syllabusText={syllabusText}
              onSyllabusChange={setSyllabusText}
            />
          </aside>

          <section className="workspace-content">
            <QuestionPaper
              paperMeta={paperMeta}
              questions={questions}
              warnings={warnings}
              swappingId={swappingId}
              reviewingId={reviewingId}
              onSwap={handleSwap}
              onApprove={handleApprove}
              onReject={handleReject}
              isGenerating={isGenerating}
            />
          </section>
        </div>
      </main>
    </div>
  );
}
