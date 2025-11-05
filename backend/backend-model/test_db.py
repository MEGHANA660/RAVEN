from supabase import create_client, Client

url = "https://nubvrpvubrrjnpziqlym.supabase.co"
key = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6Im51YnZycHZ1YnJyam5wemlxbHltIiwicm9sZSI6ImFub24iLCJpYXQiOjE3NjE1ODA2NzIsImV4cCI6MjA3NzE1NjY3Mn0.Aow_naTkbdzQe1bPbr04iSFLz3mAbMmsJq0PekUvOOA"  # use service_role key for backend only!
supabase: Client = create_client(url, key)

def test_connection():
    try:
        data = supabase.table("summaries").select("*").limit(1).execute()
        print("✅ Connected to Supabase!")
        print("Sample Data:", data)
    except Exception as e:
        print("❌ Connection failed:", e)

test_connection()
