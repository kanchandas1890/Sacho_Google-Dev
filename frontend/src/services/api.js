import sampleTrue from '../mock/true_example.json';
import sampleFalse from '../mock/false_example.json';
import sampleMisleading from '../mock/misleading_example.json';
import sampleUnverified from '../mock/unverified_example.json';
import sampleNepali from '../mock/nepali_example.json';

const API_BASE_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000';
const USE_MOCK = import.meta.env.VITE_USE_MOCK === 'true' || import.meta.env.VITE_USE_MOCK === true;

// In-memory mock database for offline demo and testing
const INITIAL_MOCKS = [
  sampleTrue,
  sampleFalse,
  sampleMisleading,
  sampleUnverified,
  sampleNepali,
];

// Persistent mock store in localStorage or memory
const STORAGE_KEY = 'sacho_mock_investigations_v1';

function loadMockStore() {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (raw) {
      const parsed = JSON.parse(raw);
      if (Array.isArray(parsed) && parsed.length > 0) {
        return parsed;
      }
    }
  } catch (err) {
    console.warn('Unable to load mock store from localStorage:', err);
  }
  return [...INITIAL_MOCKS];
}

function saveMockStore(records) {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(records));
  } catch (err) {
    console.warn('Unable to persist mock store to localStorage:', err);
  }
}

let mockDatabase = loadMockStore();

// Map simulated incremental stages for newly submitted mock items
const activeMockSimulations = new Map();

function advanceMockSimulation(id) {
  const current = activeMockSimulations.get(id);
  if (!current) return;

  const order = ['queued', 'extracting', 'researching', 'analyzing', 'reporting', 'done'];
  const currentIndex = order.indexOf(current.stage);

  if (currentIndex < order.length - 1) {
    const nextStage = order[currentIndex + 1];
    current.stage = nextStage;
    if (nextStage === 'done') {
      current.status = 'completed';
      activeMockSimulations.delete(id);
    } else {
      current.status = 'processing';
    }

    // Update in mockDatabase
    const idx = mockDatabase.findIndex((item) => item.investigation_id === id);
    if (idx !== -1) {
      mockDatabase[idx] = { ...mockDatabase[idx], stage: current.stage, status: current.status };
      saveMockStore(mockDatabase);
    }
  }
}

/**
 * Submit a new investigation request
 * @param {{ input_type: 'text'|'url'|'image', original_input: string, language: 'en'|'ne' }} payload
 */
export async function submitInvestigation(payload) {
  if (USE_MOCK) {
    await new Promise((r) => setTimeout(r, 450));

    // Choose base fixture depending on language or rotation
    let template = sampleTrue;
    if (payload.language === 'ne') {
      template = sampleNepali;
    } else {
      const rotation = [sampleTrue, sampleFalse, sampleMisleading, sampleUnverified];
      template = rotation[Math.floor(Math.random() * rotation.length)];
    }

    const newId = `mock_${Date.now()}`;
    const newRecord = {
      ...JSON.parse(JSON.stringify(template)),
      investigation_id: newId,
      status: 'processing',
      stage: 'extracting',
      input_type: payload.input_type || 'text',
      language: payload.language || 'en',
      original_input: payload.original_input,
      created_at: new Date().toISOString(),
      error: null,
    };

    activeMockSimulations.set(newId, { stage: 'extracting', status: 'processing' });
    mockDatabase = [newRecord, ...mockDatabase];
    saveMockStore(mockDatabase);

    return {
      investigation_id: newId,
      status: 'processing',
      stage: 'extracting',
      message: 'Investigation queued successfully (Sample data mode)',
    };
  }

  let response;
  if (payload.input_type === 'image') {
    const formData = new FormData();
    formData.append('file', payload.file);
    formData.append('language', payload.language || 'en');
    response = await fetch(`${API_BASE_URL}/api/investigate/image`, {
      method: 'POST',
      body: formData,
    });
  } else {
    const isUrl = payload.input_type === 'url';
    const endpoint = isUrl ? `${API_BASE_URL}/api/investigate/url` : `${API_BASE_URL}/api/investigate/text`;
    const requestBody = isUrl
      ? { url: payload.original_input, language: payload.language || 'en' }
      : { text: payload.original_input, language: payload.language || 'en' };

    response = await fetch(endpoint, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(requestBody),
    });
  }

  if (!response.ok) {
    const errorData = await response.json().catch(() => ({}));
    throw new Error(errorData.error || errorData.detail || `Server error (${response.status})`);
  }

  return response.json();
}

/**
 * Fetch an investigation record by ID
 * @param {string} id
 */
export async function getInvestigation(id) {
  if (USE_MOCK) {
    await new Promise((r) => setTimeout(r, 200));

    if (activeMockSimulations.has(id)) {
      advanceMockSimulation(id);
    }

    const item = mockDatabase.find((record) => record.investigation_id === id);
    if (!item) {
      throw new Error(`Investigation '${id}' was not found in mock store.`);
    }

    return JSON.parse(JSON.stringify(item));
  }

  const response = await fetch(`${API_BASE_URL}/api/investigations/${id}`);
  if (!response.ok) {
    if (response.status === 404) {
      throw new Error(`Investigation '${id}' was not found.`);
    }
    const errorData = await response.json().catch(() => ({}));
    throw new Error(errorData.error || errorData.detail || `Failed to fetch investigation (${response.status})`);
  }

  return response.json();
}

/**
 * Fetch past investigations history
 */
export async function getHistory() {
  if (USE_MOCK) {
    await new Promise((r) => setTimeout(r, 300));
    return JSON.parse(JSON.stringify(mockDatabase));
  }

  const response = await fetch(`${API_BASE_URL}/api/investigations`);
  if (!response.ok) {
    const errorData = await response.json().catch(() => ({}));
    throw new Error(errorData.error || errorData.detail || `Failed to fetch investigation history (${response.status})`);
  }

  return response.json();
}

/**
 * Reset mock data to original 5 schema fixtures
 */
export function resetMockData() {
  mockDatabase = [...INITIAL_MOCKS];
  activeMockSimulations.clear();
  saveMockStore(mockDatabase);
  return mockDatabase;
}

export { USE_MOCK, API_BASE_URL };
