import { SignIn } from "@/components/sign-in";

export default function Home() {
  return (
    <main className="welcome">
      <section>
        <p className="brand">Solar fault finder</p>
        <h1>Find the days your solar panels lost power</h1>
        <p className="lead">
          Upload voltage, current and sunlight readings. You get a verdict for each day, the symptom behind it and an
          estimate of the energy lost.
        </p>
        <p>When the readings are not clear enough, it says “cannot tell” instead of guessing.</p>
      </section>
      <SignIn />
    </main>
  );
}
