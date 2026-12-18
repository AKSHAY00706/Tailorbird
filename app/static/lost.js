var jokes = [
  "This page came unstitched.",
  "Our needle found the haystack, but not your page.",
  "You have reached a loose thread.",
  "We looked everywhere, even in the seam allowance.",
  "This page left to find a better job description.",
  "Error 404: pattern not found. Please measure twice."
];
document.getElementById("joke").textContent = jokes[Math.floor(Math.random() * jokes.length)];