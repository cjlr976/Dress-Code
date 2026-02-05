import React, { useEffect, useRef } from 'react';
import { doc, getDoc } from 'firebase/firestore';
import { db } from '../firebaseConfig';

export default function Home() {
  const messageRef = useRef<HTMLInputElement | null>(null);
  const docRef = doc (db, "users", "x7Z8qRuY99TT5LEQxrGo");
  
  const getData = async () => {
    const docSnap = await getDoc(docRef);
    console.log(docSnap.data());
  }

  useEffect(() => {
    getData();
  }, []);

  return (
    <div>
      <form>
        <label>Enter Message</label>
        <input type="text" ref={messageRef} />
        <button type="submit">Submit</button>
      </form>
    </div>
  );
}