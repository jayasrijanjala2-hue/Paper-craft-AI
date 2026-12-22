import React, { useMemo, useState } from 'react';
import { extractDocumentText, extractErrorMessage } from '../services/api.js';

const DEMO_PRESETS = [
  {
    id: 'db-only',
    label: 'DB Only',
    subject: 'Data Structures',
    unit: 'Unit 1',
    numberOfQuestions: 3,
    marks: 5,
    difficulty: 'Medium',
    syllabusText: '',
  },
  {
    id: 'ai-fallback',
    label: 'DB + AI Fallback',
    subject: 'Data Structures',
    unit: 'Unit 1',
    numberOfQuestions: 4,
    marks: 10,
    difficulty: 'Hard',
    syllabusText:
      'Unit 1 covers static and dynamic arrays, capacity doubling with amortized O(1) append analysis, ' +
      'singly linked lists, doubly linked lists, circular linked lists, sentinel nodes, pointer reversal, ' +
      'and Floyd cycle detection. Compare memory overhead, cache locality, and edge-case complexity across structures.',
  },
  {
    id: 'swap-demo',
    label: 'Swap Demo',
    subject: 'Operating Systems',
    unit: 'Unit 1',
    numberOfQuestions: 3,
    marks: 5,
    difficulty: 'Medium',
    syllabusText:
      'Unit 1 introduces operating system structures (monolithic vs microkernel), five-state process lifecycle, ' +
      'Process Control Block (PCB), context switching overhead, user-level vs kernel-level threads, and multicore scheduling.',
  },
];

/**
 * Form panel allowing teachers to configure a paper and paste syllabus/notes for AI fallback.
 */
export default function QuestionForm({
  onGenerate,
  isGenerating,
  subjectsData = [],
  geminiConfigured,
  syllabusText,
  onSyllabusChange,
}) {
  const [subject, setSubject] = useState('Data Structures');
  const [unit, setUnit] = useState('Unit 1');
  const [numberOfQuestions, setNumberOfQuestions] = useState(3);
  const [marks, setMarks] = useState(5);
  const [difficulty, setDifficulty] = useState('Medium');
  const [errors, setErrors] = useState({});
  const [uploading, setUploading] = useState(false);
  const [uploadError, setUploadError] = useState('');

  const matchedSubject = useMemo(() => {
    const clean = subject.trim().toLowerCase();
    return subjectsData.find((item) => item.subject.toLowerCase() === clean);
  }, [subject, subjectsData]);

  const unitOptions = matchedSubject ? matchedSubject.units : [];

  function applyPreset(preset) {
    setSubject(preset.subject);
    setUnit(preset.unit);
    setNumberOfQuestions(preset.numberOfQuestions);
    setMarks(preset.marks);
    setDifficulty(preset.difficulty);
    onSyllabusChange(preset.syllabusText);
    setErrors({});
  }

  function validate() {
    const nextErrors = {};
    const trimmedSubject = subject.trim();
    const trimmedUnit = unit.trim();
    const parsedCount = Number(numberOfQuestions);
    const parsedMarks = Number(marks);

    if (trimmedSubject.length < 2) {
      nextErrors.subject = 'Enter a subject name (at least 2 characters).';
    }
    if (!trimmedUnit) {
      nextErrors.unit = 'Enter a unit name or number.';
    }
    if (!Number.isInteger(parsedCount) || parsedCount < 1 || parsedCount > 30) {
      nextErrors.numberOfQuestions = 'Choose a whole number between 1 and 30.';
    }
    if (!Number.isInteger(parsedMarks) || parsedMarks < 1 || parsedMarks > 100) {
      nextErrors.marks = 'Marks per question must be between 1 and 100.';
    }
    if (!['Easy', 'Medium', 'Hard'].includes(difficulty)) {
      nextErrors.difficulty = 'Select Easy, Medium, or Hard.';
    }
    if (syllabusText.trim().length > 0 && syllabusText.trim().length < 15) {
      nextErrors.syllabusText =
        'Paste at least 15 characters of syllabus/notes, or leave this blank for DB-only lookup.';
    }

    setErrors(nextErrors);
    return Object.keys(nextErrors).length === 0;
  }

  function handleSubmit(event) {
    event.preventDefault();
    if (!validate()) return;

    onGenerate({
      subject: subject.trim(),
      unit: unit.trim(),
      syllabus_text: syllabusText.trim(),
      number_of_questions: Number(numberOfQuestions),
      marks: Number(marks),
      difficulty,
    });
  }

  async function handleDocumentUpload(event) {
    const file = event.target.files?.[0];
    event.target.value = '';
    if (!file) return;
    if (!validate()) return;

    setUploading(true);
    setUploadError('');
    try {
      const extracted = await extractDocumentText(file);
      onGenerate({
        subject: subject.trim(),
        unit: unit.trim(),
        syllabus_text: extracted.text,
        number_of_questions: Number(numberOfQuestions),
        marks: Number(marks),
        difficulty,
      });
    } catch (error) {
      setUploadError(extractErrorMessage(error, 'Could not extract text from the uploaded document.'));
    } finally {
      setUploading(false);
    }
  }

  return (
    <section className="panel form-panel no-print" aria-labelledby="config-heading">
      <div className="panel__header">
        <h2 id="config-heading" className="panel__title">
          Paper Configuration
        </h2>
        <p className="panel__subtitle">
          Matches existing database questions first, then uses Gemini AI only for any missing count.
        </p>
      </div>

      <div className="preset-bar" aria-label="Quick demo presets">
        <span className="preset-bar__label">Quick try:</span>
        {DEMO_PRESETS.map((preset) => (
          <button
            key={preset.id}
            type="button"
            className="preset-chip"
            onClick={() => applyPreset(preset)}
            disabled={isGenerating}
          >
            {preset.label}
          </button>
        ))}
      </div>

      <form className="config-form" onSubmit={handleSubmit} noValidate>
        <div className="form-group">
          <label htmlFor="subject-input" className="form-label">
            Subject <span className="required-mark">*</span>
          </label>
          <input
            id="subject-input"
            type="text"
            className={`form-control ${errors.subject ? 'is-invalid' : ''}`}
            list="subject-suggestions"
            value={subject}
            onChange={(e) => setSubject(e.target.value)}
            placeholder="e.g., Data Structures"
            disabled={isGenerating}
            required
          />
          <datalist id="subject-suggestions">
            {subjectsData.map((item) => (
              <option key={item.subject} value={item.subject} />
            ))}
          </datalist>
          {errors.subject && <p className="form-error">{errors.subject}</p>}
        </div>

        <div className="form-row">
          <div className="form-group">
            <label htmlFor="unit-input" className="form-label">
              Unit <span className="required-mark">*</span>
            </label>
            <input
              id="unit-input"
              type="text"
              className={`form-control ${errors.unit ? 'is-invalid' : ''}`}
              list="unit-suggestions"
              value={unit}
              onChange={(e) => setUnit(e.target.value)}
              placeholder="e.g., Unit 1"
              disabled={isGenerating}
              required
            />
            <datalist id="unit-suggestions">
              {unitOptions.map((u) => (
                <option key={u} value={u} />
              ))}
            </datalist>
            {errors.unit && <p className="form-error">{errors.unit}</p>}
          </div>

          <div className="form-group">
            <label htmlFor="difficulty-select" className="form-label">
              Difficulty <span className="required-mark">*</span>
            </label>
            <select
              id="difficulty-select"
              className={`form-control ${errors.difficulty ? 'is-invalid' : ''}`}
              value={difficulty}
              onChange={(e) => setDifficulty(e.target.value)}
              disabled={isGenerating}
            >
              <option value="Easy">Easy</option>
              <option value="Medium">Medium</option>
              <option value="Hard">Hard</option>
            </select>
            {errors.difficulty && <p className="form-error">{errors.difficulty}</p>}
          </div>
        </div>

        <div className="form-row">
          <div className="form-group">
            <label htmlFor="count-input" className="form-label">
              Questions <span className="required-mark">*</span>
            </label>
            <input
              id="count-input"
              type="number"
              min={1}
              max={30}
              className={`form-control ${errors.numberOfQuestions ? 'is-invalid' : ''}`}
              value={numberOfQuestions}
              onChange={(e) => setNumberOfQuestions(e.target.value)}
              disabled={isGenerating}
              required
            />
            {errors.numberOfQuestions && <p className="form-error">{errors.numberOfQuestions}</p>}
          </div>

          <div className="form-group">
            <label htmlFor="marks-input" className="form-label">
              Marks / Question <span className="required-mark">*</span>
            </label>
            <input
              id="marks-input"
              type="number"
              min={1}
              max={100}
              className={`form-control ${errors.marks ? 'is-invalid' : ''}`}
              value={marks}
              onChange={(e) => setMarks(e.target.value)}
              disabled={isGenerating}
              required
            />
            {errors.marks && <p className="form-error">{errors.marks}</p>}
          </div>
        </div>

        <div className="form-group">
          <label htmlFor="document-upload" className="form-label">
            Upload syllabus / notes
          </label>
          <input
            id="document-upload"
            type="file"
            className="form-control"
            accept=".pdf,.pptx,.doc,.docx,.txt,.md,.csv"
            onChange={handleDocumentUpload}
            disabled={isGenerating || uploading}
          />
          <p className="form-hint">
            PDF, PPTX, DOC/DOCX, TXT, MD, or CSV (maximum 10 MB). Text is extracted and questions are generated immediately.
          </p>
          {uploadError && <p className="form-error">{uploadError}</p>}
        </div>

        <div className="form-group">
          <div className="label-row">
            <label htmlFor="syllabus-textarea" className="form-label">
              Syllabus / Notes (for AI fallback)
            </label>
            <span className="char-counter">{syllabusText.length} chars</span>
          </div>
          <textarea
            id="syllabus-textarea"
            className={`form-control form-textarea ${errors.syllabusText ? 'is-invalid' : ''}`}
            rows={7}
            value={syllabusText}
            onChange={(e) => onSyllabusChange(e.target.value)}
            placeholder="Paste unit syllabus, lecture notes, or key topics here. Gemini will strictly use only this material if the database lacks enough questions..."
            disabled={isGenerating}
          />
          {errors.syllabusText && <p className="form-error">{errors.syllabusText}</p>}
          <p className="form-hint">
            {geminiConfigured === false
              ? 'Note: GEMINI_API_KEY is not set in backend/.env yet. Database-only lookup still works.'
              : 'AI-generated questions are never auto-trusted — you review, approve, or reject every one.'}
          </p>
        </div>

        <div className="paper-preview-math">
          <span>Estimated Total</span>
          <strong>
            {Number(numberOfQuestions) > 0 && Number(marks) > 0
              ? `${Number(numberOfQuestions) * Number(marks)} marks`
              : '—'}
          </strong>
        </div>

        <button type="submit" className="btn btn--primary btn--full" disabled={isGenerating}>
          {isGenerating ? (
            <>
              <span className="spinner" aria-hidden="true" />
              Generating Questions...
            </>
          ) : (
            'Generate Questions'
          )}
        </button>
      </form>
    </section>
  );
}
