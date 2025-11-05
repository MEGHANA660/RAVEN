import React, { useEffect, useState } from 'react'
import { supabase } from './supabaseClient'

function App() {
  const [summaries, setSummaries] = useState([])

  useEffect(() => {
  testConnection()
  fetchSummaries()
}, [])

async function testConnection() {
  const { data, error } = await supabase.from('summaries').select('*').limit(1)
  if (error) {
    console.error('❌ Connection failed:', error.message)
  } else {
    console.log('✅ Connected to Supabase! Example data:', data)
  }
}


  async function fetchSummaries() {
    const { data, error } = await supabase.from('summaries').select('*')
    if (error) console.error('Error fetching data:', error)
    else setSummaries(data)
  }

  return (
    <div style={{ padding: '20px', fontFamily: 'Arial' }}>
      <h1>📘 Supabase Summaries</h1>
      {summaries.length > 0 ? (
        summaries.map((item, i) => (
          <div key={i} style={{ marginBottom: '15px' }}>
            <h3>{item.title}</h3>
            <p>{item.summary}</p>
          </div>
        ))
      ) : (
        <p>Loading summaries or no data available...</p>
      )}
    </div>
  )
}

export default App
