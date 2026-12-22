import React from 'react';
import QuestionCard from './QuestionCard.jsx';

/**
 * Renders the generated question paper summary header, warnings, and list of QuestionCard items.
 */
export default function QuestionPaper({
  paperMeta,
  questions,
  warnings,
  swappingId,
  reviewingId,
  onSwap,
  onApprove,
  onReject,
  isGenerating,
}) {
  if (isGenerating) {
    return (
      <section className="panel paper-panel paper-panel--empty" aria-live="polite">
        <div className="empty-state">
          <div className="spinner spinner--lg spinner--dark" aria-hidden="true" />
          <h3>Building your question paper...</h3>
          <p>
            Searching the SQLite question bank first and invoking Gemini AI only if additional
            questions are needed.
          </p>
        </div>
      </section>
    );
  }

  if (!paperMeta) {
    return (
      <section className="panel paper-panel paper-panel--empty">
        <div className="empty-state">
          <div className="empty-state__icon" aria-hidden="true">
            ▤
          </div>
          <h3>Ready to craft your question paper</h3>
          <p>
            Configure your subject, unit, marks, and difficulty on the left. Paste syllabus notes
            if you want Gemini AI to fill in any missing questions.
          </p>
          <div className="empty-features">
            <div className="empty-feature">
              <strong>1. DB-First + AI Fallback</strong>
              <span>Reuses approved bank questions before calling Gemini.</span>
            </div>
            <div className="empty-feature">
              <strong>2. One-Click Swap</strong>
              <span>Replace any single question without touching the rest.</span>
            </div>
            <div className="empty-feature">
              <strong>3. Teacher Review</strong>
              <span>Approve or reject every AI-generated question.</span>
            </div>
          </div>
        </div>
      </section>
    );
  }

  const totalMarks = questions.reduce((sum, q) => sum + Number(q.marks || 0), 0);
  const dbCount = questions.filter((q) => q.source === 'database').length;
  const aiCount = questions.filter((q) => q.source === 'ai_generated').length;
  const pendingCount = questions.filter(
    (q) => q.source === 'ai_generated' && q.review_status === 'pending'
  ).length;

  return (
    <section className="panel paper-panel" aria-labelledby="paper-heading">
      <div className="paper-header">
        <div>
          <span className="paper-eyebrow">Generated Question Paper</span>
          <h2 id="paper-heading" className="paper-title">
            {paperMeta.subject} — {paperMeta.unit}
          </h2>
          <p className="paper-subtitle">
            Difficulty: <strong>{paperMeta.difficulty}</strong> ·{' '}
            {paperMeta.marksPerQuestion} {paperMeta.marksPerQuestion === 1 ? 'mark' : 'marks'} per
            question
          </p>
        </div>

        <button
          type="button"
          className="btn btn--outline btn--sm no-print"
          onClick={() => window.print()}
          disabled={questions.length === 0}
        >
          Print Paper
        </button>
      </div>

      <div className="stats-grid" aria-label="Question paper summary">
        <div className="stat-card stat-card--questions">
          <span className="stat-card__label">Questions</span>
          <strong className="stat-card__value">
            {questions.length}
            {paperMeta.requestedCount && questions.length !== paperMeta.requestedCount && (
              <span className="stat-card__sub"> / {paperMeta.requestedCount} req</span>
            )}
          </strong>
        </div>
        <div className="stat-card stat-card--marks">
          <span className="stat-card__label">Total Marks</span>
          <strong className="stat-card__value">{totalMarks}</strong>
        </div>
        <div className="stat-card stat-card--db">
          <span className="stat-card__label">Database</span>
          <strong className="stat-card__value stat-card__value--db">{dbCount}</strong>
        </div>
        <div className="stat-card stat-card--ai">
          <span className="stat-card__label">AI Generated</span>
          <strong className="stat-card__value stat-card__value--ai">
            {aiCount}
            {pendingCount > 0 && (
              <span className="stat-card__sub"> ({pendingCount} pending)</span>
            )}
          </strong>
        </div>
      </div>

      {warnings && warnings.length > 0 && (
        <div className="warnings-box no-print" role="alert">
          <strong>Important notes</strong>
          <ul>
            {warnings.map((warning, idx) => (
              <li key={idx}>{warning}</li>
            ))}
          </ul>
        </div>
      )}

      {pendingCount > 0 && (
        <div className="review-banner no-print">
          <span>
            <strong>{pendingCount}</strong> AI-generated{' '}
            {pendingCount === 1 ? 'question awaits' : 'questions await'} your review. Approve to
            save {pendingCount === 1 ? 'it' : 'them'} permanently in the question bank, or reject
            to remove.
          </span>
        </div>
      )}

      {questions.length === 0 ? (
        <div className="empty-state empty-state--compact">
          <h3>No questions available</h3>
          <p>
            No matching questions were returned for this selection. Paste syllabus notes and try
            generating again, or adjust marks/difficulty.
          </p>
        </div>
      ) : (
        <div className="questions-list">
          {questions.map((question, index) => (
            <QuestionCard
              key={question.id}
              question={question}
              index={index}
              isSwapping={swappingId === question.id}
              isReviewing={reviewingId === question.id}
              onSwap={onSwap}
              onApprove={onApprove}
              onReject={onReject}
            />
          ))}
        </div>
      )}
    </section>
  );
}
