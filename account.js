// M3 Saved-address feature shared by the Account page and zone finder
// M3 Convert address API HTTP failures into user-friendly messages

const API_BASE = "http://100.68.100.20:5000";   // real backend
//const API_BASE = "http://100.68.100.10:5000"; // node

function addressHttpErrorMessage(response, fallbackMessage, loginMessage) {
	if (window.location.protocol === "file:") {
		return "Please open this page through the deployed website so it can connect to the backend.";
	}
	if (response.status === 401) {
		return loginMessage;
	}
	if (response.status === 403) {
		return "You do not have permission to access these saved addresses.";
	}
	if (response.status === 404) {
		return "Saved-address service not found. Check the /api-be backend proxy.";
	}
	if (response.status >= 500) {
		return "Saved-address service is temporarily unavailable. Please try again.";
	}
	return fallbackMessage + " (HTTP " + response.status + ").";
}

async function readAddressResponse(response, fallbackMessage, loginMessage) {
	var result;
	try {
		result = await response.json();
	} catch (error) {
		if (!response.ok) {
			throw new Error(addressHttpErrorMessage(response, fallbackMessage, loginMessage));
		}
		throw new Error("The backend returned an invalid response.");
	}

	if (!response.ok) {
		throw new Error(
			result && typeof result.error === "string"
				? result.error
				: addressHttpErrorMessage(response, fallbackMessage, loginMessage)
		);
	}
	return result;
}

function addressErrorMessage(error, fallbackMessage) {
	if (window.location.protocol === "file:") {
		return "Please open this page through the deployed website so it can connect to the backend.";
	}
	if (error && error.name === "TypeError") {
		return "Could not connect to the backend. Please try again.";
	}
	return error && error.message ? error.message : fallbackMessage;
}

function renderSavedAddresses(addresses) {
	// M3 Render the current user's addresses returned by the backend
	var list = document.getElementById("savedAddresses");
	list.replaceChildren();

	if (addresses.length === 0) {
		document.getElementById("accountMessage").textContent =
			"You have no saved addresses yet. Search for an address on the home page and select Save Address.";
		return;
	}

	document.getElementById("accountMessage").textContent = "";
	addresses.forEach(function(address) {
		var item = document.createElement("li");
		item.className = "address-card";

		var heading = document.createElement("h3");
		heading.textContent = address.label || "Saved address";

		var details = document.createElement("p");
		details.textContent = [
			address.street_address,
			address.city + ", " + address.state + " " + address.zip_code
		].join("\n");

		item.appendChild(heading);
		item.appendChild(details);
		list.appendChild(item);
	});
}

async function loadSavedAddresses() {
	// M3 Load and display addresses for the authenticated user
	var message = document.getElementById("accountMessage");

	message.textContent = "Loading saved addresses...";
	try {
		var response = await fetch(API_BASE + "/addresses");
		var result = await readAddressResponse(
			response,
			"Could not load saved addresses.",
			"Please log in to view your saved addresses."
		);
		if (!result || !Array.isArray(result.addresses)) {
			throw new Error("The backend returned an invalid saved-address list.");
		}
		renderSavedAddresses(result.addresses);
	} catch (error) {
		document.getElementById("savedAddresses").replaceChildren();
		message.textContent = addressErrorMessage(error, "Could not load saved addresses.");
	}
}

async function saveAddress() {
	// M3 Save the most recently searched address to the logged-in user's account
	var message = document.getElementById("message");

	try {
		var loginResponse = await fetch(API_BASE + "/checkIsLoggedIn");
		var loginResult = await readAddressResponse(
			loginResponse,
			"Could not check your login status.",
			"Please log in to save addresses."
		);
		if (!loginResult.logged_in) {
			message.textContent = "Please log in to save addresses.";
			return;
		}
	} catch (error) {
		message.textContent = addressErrorMessage(error, "Could not check your login status.");
		return;
	}

	if (typeof lastSearchedAddress === "undefined" || !lastSearchedAddress) {
		message.textContent = "Search for an address before saving it.";
		return;
	}
	if (!lastSearchedAddress.zip_code) {
		message.textContent = "Could not find a ZIP code for this address. Search for a complete address.";
		return;
	}

	message.textContent = "Saving address...";
	try {
		var response = await fetch(API_BASE + "/addresses", {
			method: "POST",
			headers: { "Content-Type": "application/json" },
			body: JSON.stringify(lastSearchedAddress)
		});
		var result = await readAddressResponse(
			response,
			"Could not save this address.",
			"Please log in to save addresses."
		);
		message.textContent = result.message;
		lastSearchedAddress = null;
	} catch (error) {
		message.textContent = addressErrorMessage(error, "Could not save this address.");
	}
}

if (document.getElementById("savedAddresses")) {
	// M3 Automatically load saved addresses when the Account page is open
	loadSavedAddresses();
}
