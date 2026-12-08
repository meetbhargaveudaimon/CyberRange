import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { configureApi } from './client';
import { fetchLearningPath, fetchLearningPaths } from './learning';

const json = (body: unknown) =>
  new Response(JSON.stringify(body), {
    status: 200,
    headers: { 'Content-Type': 'application/json' },
  });

let fetchMock: ReturnType<typeof vi.fn>;

beforeEach(() => {
  fetchMock = vi.fn();
  vi.stubGlobal('fetch', fetchMock);
  configureApi({ getToken: () => null, onUnauthorized: () => {} });
});

afterEach(() => vi.unstubAllGlobals());

describe('learning API', () => {
  it('fetches the published learning paths list', async () => {
    const paths = [
      {
        id: 'path-1',
        title: 'Foundations',
        slug: 'foundations',
        description: 'Cybersecurity fundamentals',
        level: 'beginner',
        estimated_hours: 10,
      },
    ];

    fetchMock.mockResolvedValue(json(paths));

    await expect(fetchLearningPaths()).resolves.toEqual(paths);
    expect(fetchMock.mock.calls[0][0]).toBe('/api/v1/learning-paths/');
  });

  it('fetches a learning path with its courses and modules', async () => {
    const path = {
      id: 'path-1',
      title: 'Foundations',
      slug: 'foundations',
      description: 'Cybersecurity fundamentals',
      level: 'beginner',
      estimated_hours: 10,
      courses: [
        {
          id: 'course-1',
          title: 'Computer Fundamentals',
          slug: 'computer-fundamentals',
          description: 'Learn computer basics',
          sequence_order: 1,
          modules: [
            {
              id: 'module-1',
              title: 'How Computers Work',
              description: 'An introduction',
              sequence_order: 1,
              estimated_minutes: 20,
            },
          ],
        },
      ],
    };

    fetchMock.mockResolvedValue(json(path));

    await expect(fetchLearningPath('path-1')).resolves.toEqual(path);
    expect(fetchMock.mock.calls[0][0]).toBe('/api/v1/learning-paths/path-1');
  });

  it('encodes the path ID and omits authentication', async () => {
    configureApi({ getToken: () => 'test-token' });
    fetchMock.mockResolvedValue(json({}));

    await fetchLearningPath('path/with spaces');

    const [url, init] = fetchMock.mock.calls[0] as [string, RequestInit];
    expect(url).toBe('/api/v1/learning-paths/path%2Fwith%20spaces');
    expect((init.headers as Record<string, string>).Authorization).toBeUndefined();
  });
});
