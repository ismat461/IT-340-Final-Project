// Milestone 2

var firstName = document.getElementById("firstName").value;
var lastName = document.getElementById("lastName").value;
var email = document.getElementById("email").value;
var password = document.getElementById("password").value;
var confirmPassword = document.getElementById("confirmPassword").value;
var message = document.getElementById("message");

function showLoggedInUI() {
	const isLoggedIn = sessionStorage.getItem("first_name");
	if (isLoggedIn) {
		var welcomeMessage = document.getElementById("welcomeMessage");
		welcomeMessage.textContent = "Welcome, " + firstName + "!";
		welcomeMessage.hidden = false;
		document.getElementById("logoutBtn").hidden = false;
		// TODO: hide the register and login page links on the nav bar- ISMAT
	} else {
		welcomeMessage.hidden = true;
		document.getElementById("logoutBtn").hidden = true;
	}
}

function register() {
	document.getElementById("registerForm").addEventListener("submit", async function(event) {
		event.preventDefault(); // Stop the page from refreshing
		if (password !== confirmPassword) {
		    message.textContent = "Passwords do not match.";
		    return;
		}

		try {
		    var response = await fetch(API_BASE + "/register", {
		        method: "POST",
		        headers: { "Content-Type": "application/json" },
		        body: JSON.stringify({
		            firstName: firstName,
		            lastName: lastName,
		            email: email,
		            password: password
		        })
		    });

		    var result = await response.json();
		    
		    // Message = Account created! You can now log in.
		    if (response.ok) {
		        message.textContent = result.message;
		    } else {
		        message.textContent = result.error;
		    }
		} catch (error) {
		    message.textContent = "Could not connect to the backend server.";
		}
    	});
}

function togglePassword() {
        var pwdInput = document.getElementById("password");
        pwdInput.type = (pwdInput.type === "password") ? "text" : "password";
}

function login() {
	document.getElementById("loginForm").addEventListener("submit", async function(event) {
	    event.preventDefault(); // Stop the page from refreshing
	    try {
	    	var response = await fetch(API_BASE + "/login", {
	    		method: "POST",
			headers: { "Content-Type": "application/json" },
			body: JSON.stringify({ email: email, password: password })
		});

		var result = await response.json();

		if (response.ok) {
			// Message = Login successful!
			message.textContent = result.message;
			sessionStorage.setItem("first_name", firstName);      
		} else {
			message.textContent = result.error;
		}
	    } catch (error) {
		    message.textContent = "Could not connect to the backend.";
	    }
    	});	      
}

function logOut() {
	sessionStorage.clear();
	window.location.href = "LoginPage.html";
}



