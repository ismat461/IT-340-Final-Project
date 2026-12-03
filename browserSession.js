// Milestone 2
API_BASE = "/api-be";
//API_BASE = "/api-node";

// why is the function async? waits for the backend server to respond without freezing the page
async function showLoggedInUI() {
	var welcomeMessage = document.getElementById("welcomeMessage");
	var logoutBtn = document.getElementById("logoutBtn");
	var loginNavButton = document.getElementById("loginNavButton");
	try {
		var response = await fetch(API_BASE + "/checkIsLoggedIn");
		var result = await response.json();
		if (result.logged_in) {
			welcomeMessage.textContent = "Welcome, " + result.first_name + "!";
			welcomeMessage.hidden = false;
			loginNavButton.hidden = true;
			logoutBtn.hidden = false;
		}
	
	} catch (error) {
		// if the backend is down, fall through to the logged out UI
		welcomeMessage.textContent = "";
		welcomeMessage.hidden = true;
		loginNavButton.hidden = false;
		logoutBtn.hidden = true;
	}
	
}

function register() {
	document.getElementById("registerForm").addEventListener("submit", async function(event) {
		event.preventDefault(); // Stop the page from refreshing
		var firstName = document.getElementById("firstName").value;
		var lastName = document.getElementById("lastName").value;
		var email = document.getElementById("email").value;
		var password = document.getElementById("password").value;
		var confirmPassword = document.getElementById("confirmPassword").value;
		var message = document.getElementById("message");
		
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
 //M3-This function toggles the password visibility on the register page
function toggleRegisterPasswords() {
	var inputType = document.getElementById("show-password").checked ? "text" : "password";
	document.getElementById("password").type = inputType;
	document.getElementById("confirmPassword").type = inputType;
}

function login() {
	document.getElementById("loginForm").addEventListener("submit", async function(event) {
	    event.preventDefault(); // Stop the page from refreshing
	    var email = document.getElementById("email").value;
	    var password = document.getElementById("password").value;
	    var message = document.getElementById("message");
	    
	    try {
	    	var response = await fetch(API_BASE + "/login", {
	    		method: "POST",
			headers: { "Content-Type": "application/json" },
			body: JSON.stringify({
			 email: email, 
			 password: password, 
			 remember: document.getElementById("remember").checked
			 })
		});

		var result = await response.json();

		if (response.ok) {
			// Message = Login successful!
			message.textContent = result.message;     
			
		} else {
			message.textContent = result.error;
		}
	    } catch (error) {
		    message.textContent = "Could not connect to the backend.";
	    }
    	});	      
}

async function logOut() {
	await fetch(API_BASE + "/logout", {method: "POST"});
	
	window.location.href = "LoginPage.html";
}