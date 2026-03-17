const token = "eyJhbGciOiJSUzI1NiIsImtpZCI6IjUzMDcyNGQ0OTE3M2EzZWQ2YjRhMDBhYTYzNDQyMDMwMGQ3MmFlNWIiLCJ0eXAiOiJKV1QifQ.eyJpc3MiOiJodHRwczovL2FjY291bnRzLmdvb2dsZS5jb20iLCJhenAiOiIzMjU1NTk0MDU1OS5hcHBzLmdvb2dsZXVzZXJjb250ZW50LmNvbSIsImF1ZCI6IjMyNTU1OTQwNTU5LmFwcHMuZ29vZ2xldXNlcmNvbnRlbnQuY29tIiwic3ViIjoiMTAzMTI1MjgyODE0NTI0OTYyNTc3IiwiZW1haWwiOiJtdWhhbW1lZC5pYnJhaGltLm1lQGdtYWlsLmNvbSIsImVtYWlsX3ZlcmlmaWVkIjp0cnVlLCJhdF9oYXNoIjoidlRsdjZWNTUyQk43YkhzSURkY3RUZyIsImlhdCI6MTc3MzY4NTM2NiwiZXhwIjoxNzczNjg4OTY2fQ.pUkBiTYaBUigp-UkmNXjlNCTQgadlkwgAruZFDUCdx447Ap8yfTWRpxiz5LwIF3QsaP4TZZYvVIqFire-R6NkdD7TcwwVTXbhUOapvyv_UCcmfZP5i7W_b4OlNEGJ-Dg3ihoU7ldhtwKA4hoJ2nbEMU66oP6Y-ffJoB9WE9fqwnm2ao7YL-C9phAIeu4Za6ojzEZtjeCNXBR9RBcTMhnMgpo8QfLf1lntKZXbyLc9ucR32AZwXPqwCFXD0tSGyTITFqNeFyj1xAuKbN73n13yoDwnxaSmaW0LdWTtWKsRkI6Z78ANPeQ6GgOSHLojEVj62sethduIGtQVlnBvjFv4A"

async function getIdToken() {
  try {
    return token;
  } catch (error) {
    console.error('Failed to get ID token:', error);
    return null;
  }
}

export async function authenticatedFetch(url: string, options: RequestInit = {}) {
  const idToken = await getIdToken();

  return fetch(url, {
    ...options,
    headers: {
      ...options.headers,
      'Authorization': `Bearer ${idToken}`,
      'Content-Type': 'application/json'
    }
  });
}